package ru.wrtmonitor.app.data

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.filterIsInstance
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import ru.wrtmonitor.app.api.ApiResult

class RouterRepositoryRealtimeTest {
    @Test
    fun parsesTelemetryEventFromServerSentEvents() = runBlocking {
        val server = MockWebServer()
        server.enqueue(
            MockResponse()
                .setHeader("Content-Type", "text/event-stream")
                .setBody(
                    "id: 9\n" +
                        "event: telemetry.updated\n" +
                        "data: {\"device_id\":\"router-1\",\"emitted_at\":\"now\"}\n\n"
                )
        )
        server.start()
        try {
            val result = withTimeout(3_000) {
                RouterRepository(server.url("/").toString(), "token")
                    .deviceEvents("router-1")
                    .first()
            }
            assertTrue(result is ApiResult.Success)
            val event = (result as ApiResult.Success).data
            assertEquals("telemetry.updated", event.type)
            assertEquals("router-1", event.deviceId)
            assertEquals("Bearer token", server.takeRequest().getHeader("Authorization"))
        } finally {
            server.shutdown()
        }
    }

    @Test
    fun reconnectsEventStreamAfterNetworkFailure() = assertEventStreamReconnects(
        MockResponse().setResponseCode(503)
    )

    @Test
    fun reconnectsEventStreamAfterCleanClose() = assertEventStreamReconnects(
        MockResponse().setHeader("Content-Type", "text/event-stream").setBody(": keepalive\n\n")
    )

    private fun assertEventStreamReconnects(firstResponse: MockResponse) = runBlocking {
        val server = MockWebServer()
        server.enqueue(firstResponse)
        server.enqueue(
            MockResponse()
                .setHeader("Content-Type", "text/event-stream")
                .setBody(
                    "id: 10\n" +
                        "event: telemetry.updated\n" +
                        "data: {\"device_id\":\"router-1\",\"emitted_at\":\"recovered\"}\n\n"
                )
        )
        server.start()
        try {
            val result = withTimeout(3_000) {
                RouterRepository(server.url("/").toString(), "token")
                    .reconnectingDeviceEvents(
                        deviceId = "router-1",
                        initialDelayMs = 5,
                        maximumDelayMs = 10,
                    )
                    .filterIsInstance<ApiResult.Success<*>>()
                    .first()
            }
            val event = result.data as ru.wrtmonitor.app.api.dto.DeviceEventDto
            assertEquals("recovered", event.emittedAt)
            assertEquals(2, server.requestCount)
        } finally {
            server.shutdown()
        }
    }
}

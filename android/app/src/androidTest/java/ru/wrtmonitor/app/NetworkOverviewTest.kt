package ru.wrtmonitor.app

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.platform.app.InstrumentationRegistry
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import ru.wrtmonitor.app.api.dto.DeviceDto
import ru.wrtmonitor.app.api.dto.TelemetryHistoryPointDto
import ru.wrtmonitor.app.api.parseNetworkClient
import ru.wrtmonitor.app.ui.screens.NetworkTree
import ru.wrtmonitor.app.ui.screens.TelemetryChart
import ru.wrtmonitor.app.ui.theme.WrtMonitorTheme

class NetworkOverviewTest {
    @get:Rule val ui = createComposeRule()
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test
    fun mapFiltersAndOpensTheMatchedClient() {
        val router = DeviceDto("r", "Office", "", "", "", "online", null)
        val clients = listOf("Home", "Guest").mapIndexed { index, ssid ->
            parseNetworkClient(JSONObject().put("id", ssid).put("display_name", "Test $index")
                .put("mac", "02:00:00:00:00:0$index").put("online", index == 0)
                .put("connection_type", "wifi").put("wifi_ssid", ssid).put("wifi_band", "5g"))
        }
        var opened = ""
        ui.setContent {
            WrtMonitorTheme(darkTheme = false) {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    NetworkTree(router, clients, false, false, {}) { opened = it.id }
                }
            }
        }
        val filter = ui.onNodeWithText(context.getString(R.string.map_only_online))
        filter.performClick()
        ui.onNodeWithText("Test 1").assertDoesNotExist()
        filter.performClick()
        ui.onNodeWithText(context.getString(R.string.map_fold)).performClick()
        ui.onNodeWithText("Test 0").assertDoesNotExist()
        ui.onNode(hasSetTextAction()).performTextInput("020000000001")
        ui.onNodeWithText("Test 1").performScrollTo().performClick()
        ui.onNodeWithText(context.getString(R.string.client_main_settings)).performScrollTo().performClick()
        ui.runOnIdle { assertEquals("Guest", opened) }
    }

    @Test
    fun graphSelectsSampleAndKeepsOneSeriesVisible() {
        val points = (0..2).map {
            TelemetryHistoryPointDto("2026-01-01T10:0${it}:00Z", it * 100L, 70L, null, null, null, null, null, null, null)
        }
        ui.setContent { WrtMonitorTheme(darkTheme = true) { TelemetryChart(points, "traffic", "live") } }
        ui.onNodeWithContentDescription(context.getString(R.string.map_graph_hint)).performTouchInput { click(center) }
        ui.onNodeWithText("100 bit/s").assertExists()
        val receive = ui.onNodeWithText(context.getString(R.string.receive_rate))
        receive.performClick().assertIsOff()
        ui.onNodeWithText(context.getString(R.string.transmit_rate)).assertIsOn()
        receive.performClick().assertIsOn()
    }
}

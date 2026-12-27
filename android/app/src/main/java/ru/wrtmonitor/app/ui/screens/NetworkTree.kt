package ru.wrtmonitor.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import ru.wrtmonitor.app.R
import ru.wrtmonitor.app.api.dto.DeviceDto
import ru.wrtmonitor.app.api.dto.NetworkClientDto
import ru.wrtmonitor.app.ui.components.RouterPageHeader

@Composable
internal fun NetworkPath(
    device: DeviceDto, fresh: Boolean, wan: Boolean?, count: Int?,
    openInternet: () -> Unit, openMap: () -> Unit, openClients: () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    val line = colors.primary.copy(alpha = .4f)
    Row(Modifier.fillMaxWidth().drawBehind {
        for (x in listOf(1f, 2f)) {
            val center = size.width * x / 3f
            val radius = size.width / 6f - 22.dp.toPx()
            drawLine(line, Offset(center - radius, 21.dp.toPx()), Offset(center + radius, 21.dp.toPx()), 1.dp.toPx())
        }
    }) {
        PathNode(Icons.Outlined.Public, stringResource(R.string.internet), stringResource(
            when {
                !fresh || wan == null -> R.string.no_data
                wan -> R.string.online
                else -> R.string.offline
            }
        ), openInternet)
        PathNode(Icons.Outlined.Router, stringResource(R.string.network_map), device.model, openMap)
        PathNode(Icons.Outlined.Devices, stringResource(R.string.clients),
            if (fresh && count != null) stringResource(R.string.clients_online_count, count) else stringResource(R.string.no_data), openClients)
    }
    if (!fresh) Text(stringResource(R.string.map_snapshot), color = colors.tertiary, style = MaterialTheme.typography.bodySmall)
}

@Composable
private fun RowScope.PathNode(icon: ImageVector, label: String, hint: String, action: () -> Unit) {
    Column(Modifier.weight(1f).clickable(onClick = action).padding(5.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Icon(icon, null, Modifier.size(32.dp), tint = MaterialTheme.colorScheme.primary)
        Text(label, style = MaterialTheme.typography.labelLarge, textAlign = TextAlign.Center)
        Text(hint, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
    }
}

@Composable
internal fun NetworkViewSwitch(map: Boolean, switch: () -> Unit) {
    TabRow(selectedTabIndex = if (map) 1 else 0) {
        Tab(!map, { if (map) switch() }, text = { Text(stringResource(R.string.clients)) })
        Tab(map, { if (!map) switch() }, text = { Text(stringResource(R.string.network_map)) })
    }
}

private fun NetworkClientDto.branch() = when (connectionType) {
    "wifi" -> "wifi:${wifiBand.orEmpty()}:${wifiSsid.orEmpty()}"
    "wired", "ethernet" -> "wired"
    else -> "unknown"
}

@Composable
internal fun NetworkTree(
    device: DeviceDto, clients: List<NetworkClientDto>, stale: Boolean,
    loading: Boolean, refresh: () -> Unit, open: (NetworkClientDto) -> Unit,
) {
    var query by rememberSaveable(device.id) { mutableStateOf("") }
    var online by rememberSaveable(device.id) { mutableStateOf(false) }
    var folded by rememberSaveable(device.id) { mutableStateOf(listOf<String>()) }
    var selected by rememberSaveable(device.id) { mutableStateOf<String?>(null) }
    val colors = MaterialTheme.colorScheme
    val groups = remember(clients, query, online) {
        val term = query.trim()
        clients.filter { c ->
            (!online || c.online) && (listOf(c.displayName, c.hostname, c.currentIpv4, c.ipAddress, c.mac, c.wifiSsid)
                .any { it?.contains(term, ignoreCase = true) == true } ||
                c.mac.replace(":", "").contains(term.replace("-", "").replace(":", ""), true))
        }.sortedByDescending { it.online }.groupBy { it.branch() }
    }
    RouterPageHeader(device.name, stringResource(R.string.clients_summary_value, clients.size, clients.count { it.online }), loading, refresh)
    if (!loading && (stale || device.status != "online")) Text(stringResource(R.string.map_snapshot), color = colors.tertiary)
    OutlinedTextField(
        value = query, onValueChange = { query = it; folded = emptyList() },
        modifier = Modifier.fillMaxWidth(), singleLine = true,
        placeholder = { Text(stringResource(R.string.client_search_hint)) },
        leadingIcon = { Icon(Icons.Outlined.Search, null) },
        trailingIcon = {
            if (query.isNotEmpty()) IconButton(onClick = { query = ""; folded = emptyList() }) {
                Icon(Icons.Outlined.Close, stringResource(R.string.map_clear))
            }
        },
    )
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        FilterChip(online, { online = !online }, label = { Text(stringResource(R.string.map_only_online)) })
        Spacer(Modifier.weight(1f))
        val expanded = groups.keys.any { it !in folded }
        TextButton(onClick = { folded = if (expanded) groups.keys.toList() else emptyList() }, enabled = groups.isNotEmpty()) {
            Text(stringResource(if (expanded) R.string.map_fold else R.string.map_expand))
        }
    }
    if (loading && groups.isEmpty()) LinearProgressIndicator(Modifier.fillMaxWidth())
    if (groups.isEmpty() && !loading) Text(stringResource(R.string.client_filter_empty))
    groups.forEach { (id, members) ->
        val first = members.first()
        val title = when (id) {
            "wired" -> stringResource(R.string.client_connection_wired)
            "unknown" -> stringResource(R.string.client_connection_unknown)
            else -> listOfNotNull(clientConnectionLabel(first), first.wifiSsid?.takeIf { it.isNotBlank() }).joinToString(" · ")
        }
        val expanded = id !in folded
        Surface(
            onClick = { folded = if (expanded) folded + id else folded - id },
            shape = MaterialTheme.shapes.small, color = colors.surfaceContainerLow,
        ) {
            Row(Modifier.fillMaxWidth().padding(12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Icon(when (id) {
                    "wired" -> Icons.Outlined.Cable
                    "unknown" -> Icons.Outlined.Devices
                    else -> Icons.Outlined.Wifi
                }, null, tint = colors.primary)
                Column(Modifier.weight(1f)) {
                    Text(title, style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.client_segment_summary, members.size, members.count { it.online }), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
                }
                Icon(if (expanded) Icons.Outlined.ExpandLess else Icons.Outlined.ExpandMore, stringResource(if (expanded) R.string.collapse else R.string.expand))
            }
        }
        if (expanded) Column {
            members.forEachIndexed { index, client ->
                val active = selected == client.id
                Column(Modifier.drawBehind {
                    val x = 20.dp.toPx()
                    val y = 31.dp.toPx()
                    drawLine(colors.outlineVariant, Offset(x, 0f), Offset(x, if (index == members.lastIndex) y else size.height), 1.dp.toPx())
                    drawLine(colors.outlineVariant, Offset(x, y), Offset(36.dp.toPx(), y), 1.dp.toPx())
                }.padding(start = 36.dp)) {
                    Surface(
                        onClick = { selected = if (active) null else client.id },
                        shape = MaterialTheme.shapes.small,
                        color = if (active) colors.primaryContainer else colors.surface,
                    ) {
                        Row(Modifier.fillMaxWidth().heightIn(min = 62.dp).padding(8.dp), verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            Icon(clientIcon(client), null, tint = if (client.online) colors.secondary else colors.onSurfaceVariant)
                            Column(Modifier.weight(1f)) {
                                Text(clientDisplayName(client), style = MaterialTheme.typography.titleSmall)
                                Text(client.currentIpv4 ?: client.ipAddress ?: client.mac, style = MaterialTheme.typography.bodySmall)
                            }
                            Text(stringResource(if (client.online) R.string.online else R.string.offline),
                                color = if (client.online) colors.secondary else colors.onSurfaceVariant, style = MaterialTheme.typography.labelSmall)
                        }
                    }
                    if (active) {
                        Text(listOfNotNull(client.mac, client.networkInterface, client.signalDbm?.let { stringResource(R.string.map_signal, it) })
                            .joinToString(" · "), Modifier.padding(8.dp), style = MaterialTheme.typography.bodySmall)
                        TextButton(onClick = { open(client) }) { Text(stringResource(R.string.client_main_settings)) }
                    }
                }
            }
        }
    }
}

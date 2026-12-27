package ru.wrtmonitor.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.enableEdgeToEdge
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val transparent = SystemBarStyle.auto(0, 0)
        enableEdgeToEdge(statusBarStyle = transparent, navigationBarStyle = transparent)
        setContent { WrtMonitorApp() }
    }
}

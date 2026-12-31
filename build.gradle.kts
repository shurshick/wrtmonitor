plugins {
    id("com.android.application") version "9.5.3" apply false
    // CodeQL's Kotlin extractor requires a compiler below 2.4.30.
    id("org.jetbrains.kotlin.plugin.compose") version "2.4.21" apply false
}

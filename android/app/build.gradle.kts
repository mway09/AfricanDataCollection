plugins { id("com.android.application"); id("org.jetbrains.kotlin.android"); id("org.jetbrains.kotlin.plugin.compose") }
android { namespace = "org.africandatacollection"; compileSdk = 35
 defaultConfig { applicationId = "org.africandatacollection"; minSdk = 26; targetSdk = 35; versionCode = 1; versionName = "0.1.0" }
 signingConfigs { getByName("debug") { storeFile = file("../debug.keystore"); storePassword = "android"; keyAlias = "androiddebugkey"; keyPassword = "android" } }; buildTypes { getByName("debug") { signingConfig = signingConfigs.getByName("debug") } }; buildFeatures { compose = true }; compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }; kotlinOptions { jvmTarget = "17" }
}
dependencies { implementation(platform("androidx.compose:compose-bom:2025.02.00")); implementation("androidx.activity:activity-compose:1.10.1"); implementation("androidx.compose.ui:ui"); implementation("androidx.compose.ui:ui-tooling-preview"); implementation("androidx.compose.material3:material3"); implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7"); implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0"); debugImplementation("androidx.compose.ui:ui-tooling") }


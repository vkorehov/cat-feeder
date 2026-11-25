plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
// the server's push (FCM, DESIGN.md 11) needs the Firebase project's app/google-services.json (none yet for the
// feeder): without it the app builds and runs, PushService.register() logs "no Firebase" and no push arrives
if (file("google-services.json").exists())
    apply(plugin = "com.google.gms.google-services")

android {
    namespace = "com.feeder.setup"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.feeder.setup"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"   // BleOp, Screen: the test driver
        // the feeder server's plain HTTP port for the app (SOFTWARE.md: 8093 on the Raspberry Pi, clear of 8090-8092 there);
        // -PfeederServer=http://127.0.0.1:8093 for a test build against a local server through adb reverse
        buildConfigField("String", "SERVER", "\"${findProperty("feederServer") ?: "http://192.168.1.159:8093"}\"")
    }
    buildFeatures {
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    // the server's push for the failed-feeding alarm and the silence notices (DESIGN.md 11): Firebase Cloud
    // Messaging, the app's only library
    implementation(platform("com.google.firebase:firebase-bom:33.7.0"))
    implementation("com.google.firebase:firebase-messaging")
    // host unit tests (src/test: ScheduleTest); org.json is Android's, a stub on the JVM: the real one for the tests
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    // the BLE test driver (src/androidTest/.../BleOp.kt, Screen.kt) only
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")
}

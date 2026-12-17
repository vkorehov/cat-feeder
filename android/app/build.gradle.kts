import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
// the server's push (FCM, DESIGN.md 11) needs the Firebase project's app/google-services.json (project
// cat-feeder-ace438; the file is not in git): without it the app builds and runs, PushService.register() logs "no Firebase" and no push arrives
if (file("google-services.json").exists())
    apply(plugin = "com.google.gms.google-services")

// the release key (user 2026-12-04: the app shared from our own server, Google's free limited-distribution account):
// .secrets/android-release.{jks,pass,properties}, made once with keytool, never in git; its password only from the
// file. Lost key = no update can be installed over the app: keep a copy of .secrets.
val releaseProps = Properties().apply {
    rootProject.file("../.secrets/android-release.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}

android {
    namespace = "com.feeder.setup"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.feeder.setup"
        minSdk = 26
        targetSdk = 35
        // raised for every published build (android/publish.sh refuses a version the server already has); the app
        // offers an update when the server's is higher (Update.kt)
        versionCode = 16
        versionName = "1.0.15"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"   // BleOp, Screen: the test driver
    }
    signingConfigs {
        create("release") {
            if (releaseProps.isNotEmpty()) {
                storeFile = file(releaseProps.getProperty("storeFile"))
                storePassword = file(releaseProps.getProperty("passwordFile")).readText().trim()
                keyAlias = releaseProps.getProperty("keyAlias")
                keyPassword = storePassword
            }
        }
    }
    buildTypes {
        debug {
            // the bench: the Pi's plain HTTP app port on the LAN (SOFTWARE.md); -PfeederServer=http://127.0.0.1:8093
            // for a local server through adb reverse
            buildConfigField("String", "SERVER", "\"${findProperty("feederServer") ?: "http://192.168.1.159:8093"}\"")
            // the boards' own address of the server, "host:port" (mTLS, server/main.go): written to a board at its
            // setup (firmware/bl616_common/api.h, DESIGN.md 3.4); -PfeederBoardServer=host:port for another server
            buildConfigField("String", "BOARD_SERVER", "\"${findProperty("feederBoardServer") ?: "192.168.1.159:8444"}\"")
        }
        release {
            // the public name: the app's TLS port (server/public.go, the router's 443); no plain HTTP at all
            // (src/release/res/xml/network_security_config.xml)
            buildConfigField("String", "SERVER", "\"https://chaplin-feeder.duckdns.org\"")
            // the boards stay on the Pi's private address (server/public.go: 8444 is not forwarded)
            buildConfigField("String", "BOARD_SERVER", "\"${findProperty("feederBoardServer") ?: "192.168.1.159:8444"}\"")
            signingConfig = signingConfigs.getByName("release").takeIf { releaseProps.isNotEmpty() }
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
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
    // Messaging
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

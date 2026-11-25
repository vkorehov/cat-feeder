plugins {
    id("com.android.application") version "8.7.3" apply false
    id("org.jetbrains.kotlin.android") version "2.0.21" apply false
    // reads app/google-services.json (the Firebase project): applied by app/ only when that file is there
    id("com.google.gms.google-services") version "4.4.2" apply false
}

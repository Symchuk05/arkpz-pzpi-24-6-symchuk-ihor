# Retrofit + kotlinx.serialization
-keepattributes Signature, InnerClasses, EnclosingMethod, *Annotation*
-keep,includedescriptorclasses class ua.orbitlab.mobile.data.remote.**$$serializer { *; }
-keepclassmembers class ua.orbitlab.mobile.data.remote.** {
    *** Companion;
}
-keepclasseswithmembers class ua.orbitlab.mobile.data.remote.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-dontwarn org.jetbrains.annotations.**

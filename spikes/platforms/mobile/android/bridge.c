/* JNI is limited to the Activity's own UI thread. Keep ANativeWindow retained
   for exactly as long as a live Carrot renderer potentially references it. */
#include <android/native_window_jni.h>
#include <jni.h>
#include <stdint.h>
#include <stdlib.h>
#include "../sprout_mobile.h"

static ANativeWindow *retained;
static uintptr_t game;

static void close_game(void) {
    if (game) { sprout_mobile_close(game); game = 0; }
    if (retained) { ANativeWindow_release(retained); retained = NULL; }
}

JNIEXPORT jint JNICALL Java_org_sprout_spike_Probe_open(
    JNIEnv *env, jobject self, jobject surface, jint width, jint height) {
    (void)self;
    close_game();
    if (!surface || width <= 0 || height <= 0) return -1;
    retained = ANativeWindow_fromSurface(env, surface);
    if (!retained) return -1;
    int result = sprout_mobile_open(1, (uintptr_t)retained, (uint32_t)width, (uint32_t)height, &game);
    if (result != 1) close_game();
    return result;
}
JNIEXPORT jint JNICALL Java_org_sprout_spike_Probe_draw(JNIEnv *e, jobject s, jboolean pressed) {
    (void)e; (void)s;
    return sprout_mobile_draw(game, pressed);
}
JNIEXPORT void JNICALL Java_org_sprout_spike_Probe_close(JNIEnv *e, jobject s) {
    (void)e; (void)s; close_game();
}
JNIEXPORT jbyteArray JNICALL Java_org_sprout_spike_Probe_clip(JNIEnv *env, jobject self) {
    (void)self;
    size_t n = sprout_mobile_click(NULL, 0);
    if (n < 44 || n > 16384) return NULL;
    uint8_t *wave = malloc(n);
    if (!wave) return NULL;
    if (sprout_mobile_click(wave, n) != n) { free(wave); return NULL; }
    jbyteArray bytes = (*env)->NewByteArray(env, (jsize)n);
    if (bytes) (*env)->SetByteArrayRegion(env, bytes, 0, (jsize)n, (const jbyte *)wave);
    free(wave);
    return bytes;
}

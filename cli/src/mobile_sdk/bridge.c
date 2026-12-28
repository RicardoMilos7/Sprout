/* Android transfers its reusable ARGB array. No game state, audio, or
 * permissions live in JNI; the activity owns all calls on its UI thread. */
#include <jni.h>
#include "sprout_game.h"
#define API(name) Java_org_sprout_engine_GameScreen_##name
JNIEXPORT jlong JNICALL API(nOpen)(JNIEnv *e,jclass c){
    (void)e;(void)c;
    return sprout_game_mobile_abi()==1 ? (jlong)sprout_game_mobile_open() : 0;
}
JNIEXPORT jint JNICALL API(nWidth)(JNIEnv *e,jclass c){(void)e;(void)c;return (jint)sprout_game_mobile_width();}
JNIEXPORT jint JNICALL API(nHeight)(JNIEnv *e,jclass c){(void)e;(void)c;return (jint)sprout_game_mobile_height();}
JNIEXPORT void JNICALL API(nActive)(JNIEnv *e,jclass c,jlong game,jboolean active){
    (void)e;(void)c;sprout_game_mobile_active((uintptr_t)game,active?1u:0u);
}
JNIEXPORT void JNICALL API(nTouch)(JNIEnv *e,jclass c,jlong game,jint action,jint id,jint x,jint y){
    (void)e;(void)c;sprout_game_mobile_touch((uintptr_t)game,(uint32_t)action,(uint32_t)id,(int32_t)x,(int32_t)y);
}
JNIEXPORT jboolean JNICALL API(nFrame)(JNIEnv *e,jclass c,jlong game,jint elapsed,jintArray image){
    (void)c;if(!game||elapsed<0||!image)return JNI_FALSE;
    jsize n=(*e)->GetArrayLength(e,image);
    jint *out=(*e)->GetIntArrayElements(e,image,NULL);if(!out)return JNI_FALSE;
    const int ok=sprout_game_mobile_frame((uintptr_t)game,(uint32_t)elapsed,(uint32_t*)out,(size_t)n);
    (*e)->ReleaseIntArrayElements(e,image,out,ok?0:JNI_ABORT);
    return ok?JNI_TRUE:JNI_FALSE;
}
JNIEXPORT void JNICALL API(nClose)(JNIEnv *e,jclass c,jlong game){(void)e;(void)c;sprout_game_mobile_close((uintptr_t)game);}

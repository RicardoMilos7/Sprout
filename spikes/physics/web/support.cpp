// What Jolt expects from a C and C++ library, for a browser module that has
// neither. The page runs physics on one thread, so locks have nothing to do.
// Carrot's runtime provides malloc, free, memcpy and the other basic functions.
#include <Jolt/Jolt.h>
#include <Jolt/ObjectStream/SerializableObject.h>
#include <condition_variable>
#include <cstdarg>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <shared_mutex>
#include <thread>

void std::mutex::lock() {}
void std::mutex::unlock() noexcept {}
std::mutex::~mutex() noexcept {}
std::condition_variable::~condition_variable() {}
std::__shared_mutex_base::__shared_mutex_base() {}
void std::__shared_mutex_base::lock() {}
void std::__shared_mutex_base::unlock() {}
void std::__shared_mutex_base::lock_shared() {}
void std::__shared_mutex_base::unlock_shared() {}
unsigned std::thread::hardware_concurrency() noexcept { return 1; }
void std::__libcpp_verbose_abort(const char *, ...) noexcept { __builtin_trap(); }

// Every Jolt class allocates through JPH::Allocate. Nothing here uses the global
// operator new, so nothing can reach its delete either.
void operator delete(void *, std::size_t) noexcept { __builtin_trap(); }

extern "C" {
void *malloc(size_t);
void free(void *);
void abort() { __builtin_trap(); }
[[noreturn]] void __cxa_pure_virtual() { __builtin_trap(); }
// The module never exits: its page drops the whole memory instead.
void *__dso_handle = nullptr;
int __cxa_atexit(void (*)(void *), void *, void *) { return 0; }
int sched_yield() { return 0; }
int tolower(int c) { return c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c; }
// Jolt formats text for its debug output only, which has nowhere to go here.
int vsnprintf(char *out, size_t size, const char *, va_list) {
    if (size > 0) out[0] = 0;
    return 0;
}
wchar_t *wmemchr(const wchar_t *from, wchar_t wanted, size_t count) {
    for (; count > 0; --count, ++from)
        if (*from == wanted) return const_cast<wchar_t *>(from);
    return nullptr;
}
// Exact, as C asks: a step is a doubled divisor of at least half of what is left,
// and such a subtraction never rounds.
float fmodf(float x, float y) {
    float left = __builtin_fabsf(x);
    const float by = __builtin_fabsf(y);
    if (!(by > 0) || !(left < __builtin_inff())) return __builtin_nanf("");
    while (left >= by) {
        float step = by;
        while (left - step >= step) step *= 2;
        left -= step;
    }
    return __builtin_copysignf(left, x);
}
}

// Carrot gives a page 64 KiB of stack, and Jolt's contacts alone need more
// (carrot#2166). So the bridge runs on a stack of its own; a page has one thread
// and the bridge never calls back, so two calls never share it.
__asm__(R"(
    .globaltype __stack_pointer, i32
    .section .text.sprout_with_stack,"",@
    .hidden sprout_with_stack
    .globl sprout_with_stack
    .type sprout_with_stack,@function
sprout_with_stack:
    .functype sprout_with_stack (i32, i32, i32) -> ()
    .local i32
    global.get __stack_pointer
    local.set 3
    local.get 0
    global.set __stack_pointer
    local.get 2
    local.get 1
    call_indirect (i32) -> ()
    local.get 3
    global.set __stack_pointer
    end_function
)");
extern "C" void sprout_with_stack(void *top, void (*run)(void *), void *argument);
extern "C" void sprout_web_run(void (*run)(void *), void *argument) {
    alignas(16) static unsigned char stack[1 << 20];
    sprout_with_stack(stack + sizeof(stack), run, argument);
}

// The original block sits just before the aligned one, so one free serves both kinds.
JPH_NAMESPACE_BEGIN
static void *AllocateAligned(size_t size, size_t alignment) {
    if (alignment < 16) alignment = 16;
    if (size > SIZE_MAX - alignment - sizeof(void *)) return nullptr;
    void *block = malloc(size + alignment + sizeof(void *));
    if (!block) return nullptr;
    const uintptr_t start = reinterpret_cast<uintptr_t>(block) + sizeof(void *);
    const uintptr_t place = (start + alignment - 1) & ~uintptr_t(alignment - 1);
    void *result = reinterpret_cast<void *>(place);
    static_cast<void **>(result)[-1] = block;
    return result;
}
static void Release(void *block) {
    if (block) free(static_cast<void **>(block)[-1]);
}
static void *AllocateBlock(size_t size) { return AllocateAligned(size, 16); }
static void *ReallocateBlock(void *block, size_t old_size, size_t new_size) {
    void *result = AllocateBlock(new_size);
    if (result && block) {
        memcpy(result, block, old_size < new_size ? old_size : new_size);
        Release(block);
    }
    return result;
}
AllocateFunction Allocate = nullptr;
ReallocateFunction Reallocate = nullptr;
FreeFunction Free = nullptr;
AlignedAllocateFunction AlignedAllocate = nullptr;
AlignedFreeFunction AlignedFree = nullptr;
void RegisterDefaultAllocator() {
    Allocate = AllocateBlock;
    Reallocate = ReallocateBlock;
    Free = Release;
    AlignedAllocate = AllocateAligned;
    AlignedFree = Release;
}

// Normally in ObjectStream, Jolt's file format, which this build leaves out.
JPH_IMPLEMENT_SERIALIZABLE_ABSTRACT(SerializableObject) {}
JPH_NAMESPACE_END

/* Carrot allocates a 64 KiB signal stack for each thread and never frees it
 * (RicardoMilos7/carrot#2157). It hands that block to sigaltstack, which is
 * where it can be told apart from every leak that would be Sprout's own. */
struct signal_stack {
    void *start;
    int flags;
    unsigned long size;
};

void __lsan_ignore_object(const void *block);
int __real_sigaltstack(const struct signal_stack *next, struct signal_stack *old);

int __wrap_sigaltstack(const struct signal_stack *next, struct signal_stack *old) {
    if (next && next->start && next->size == 65536) {
        __lsan_ignore_object(next->start);
    }
    return __real_sigaltstack(next, old);
}

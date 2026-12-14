/* SPDX-License-Identifier: Apache-2.0 */

#include <zephyr/kernel.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/printk.h>
#include <errno.h>
#include <stdbool.h>

extern void nsi_exit(int status);

K_THREAD_STACK_DEFINE(stack_a, 4096);
K_THREAD_STACK_DEFINE(stack_b, 4096);

static struct k_thread thread_a;
static struct k_thread thread_b;
static struct k_sem sem;
static atomic_t sequence;

static int passed;
static int failed;

struct waiter {
    atomic_t entered;
    atomic_t completed;
    int ret;
    int order;
};

static struct waiter a;
static struct waiter b;

static void report(const char *test,
                   const char *uid, bool pass)
{
    printk("RESULT,%s,%s,%s\n",
           test, uid, pass ? "PASS" : "FAIL");

    if (pass) {
        passed++;
    } else {
        failed++;
    }
}

static void reset_waiter(struct waiter *w)
{
    atomic_set(&w->entered, 0);
    atomic_set(&w->completed, 0);
    w->ret = -999;
    w->order = 0;
}

static void wait_for_sem(void *p1, void *p2, void *p3)
{
    struct waiter *w = p1;

    ARG_UNUSED(p2);
    ARG_UNUSED(p3);

    atomic_set(&w->entered, 1);

    w->ret = k_sem_take(&sem, K_FOREVER);

    if (w->ret == 0) {
        w->order = atomic_inc(&sequence) + 1;
    }

    atomic_set(&w->completed, 1);
}

static void test_acquisition(void)
{
    k_sem_init(&sem, 2, 2);

    unsigned int before = k_sem_count_get(&sem);
    int ret = k_sem_take(&sem, K_NO_WAIT);
    unsigned int after = k_sem_count_get(&sem);

    printk("OBS,TC-SEM-01,before=%u,after=%u,ret=%d\n",
           before, after, ret);

    report("TC-SEM-01", "ZEP-SRS-5-7",
           before == 2 && after == 1 && ret == 0);
}

static void test_blocking(void)
{
    k_sem_init(&sem, 0, 1);
    reset_waiter(&a);
    atomic_set(&sequence, 0);

    k_thread_create(&thread_a, stack_a,
                    K_THREAD_STACK_SIZEOF(stack_a),
                    wait_for_sem, &a, NULL, NULL,
                    1, 0, K_NO_WAIT);

    k_sleep(K_MSEC(20));

    bool entered = atomic_get(&a.entered) == 1;
    bool completed_before = atomic_get(&a.completed) == 1;

    k_sem_give(&sem);

    int joined = k_thread_join(&thread_a, K_MSEC(200));
    bool completed_after = atomic_get(&a.completed) == 1;

    printk("OBS,TC-SEM-02,entered=%d,before=%d,after=%d,ret=%d,join=%d\n",
           entered, completed_before,
           completed_after, a.ret, joined);

    report("TC-SEM-02", "ZEP-SRS-5-8",
           entered && !completed_before &&
           completed_after && a.ret == 0 && joined == 0);

    if (joined != 0) {
        k_thread_abort(&thread_a);
    }
}

static void test_timeout(void)
{
    k_sem_init(&sem, 0, 1);

    uint32_t start = k_uptime_get_32();
    int ret = k_sem_take(&sem, K_MSEC(100));
    uint32_t elapsed = k_uptime_get_32() - start;

    printk("OBS,TC-SEM-03,requested_ms=100,elapsed_ms=%u,ret=%d\n",
           elapsed, ret);

    report("TC-SEM-03", "ZEP-SRS-5-10",
           ret == -EAGAIN && elapsed >= 100);
}

static void test_no_wait(void)
{
    k_sem_init(&sem, 0, 1);

    int ret = k_sem_take(&sem, K_NO_WAIT);

    printk("OBS,TC-SEM-04,ret=%d,count=%u\n",
           ret, k_sem_count_get(&sem));

    report("TC-SEM-04", "ZEP-SRS-5-11",
           ret == -EBUSY && k_sem_count_get(&sem) == 0);
}

static void test_priority(void)
{
    k_sem_init(&sem, 0, 1);
    reset_waiter(&a);
    reset_waiter(&b);
    atomic_set(&sequence, 0);

    /* Lower-priority waiter arrives first. */
    k_thread_create(&thread_a, stack_a,
                    K_THREAD_STACK_SIZEOF(stack_a),
                    wait_for_sem, &a, NULL, NULL,
                    3, 0, K_NO_WAIT);

    k_sleep(K_MSEC(20));

    /* Higher-priority waiter arrives later. */
    k_thread_create(&thread_b, stack_b,
                    K_THREAD_STACK_SIZEOF(stack_b),
                    wait_for_sem, &b, NULL, NULL,
                    1, 0, K_NO_WAIT);

    k_sleep(K_MSEC(20));

    bool both_waiting =
        atomic_get(&a.entered) &&
        atomic_get(&b.entered) &&
        !atomic_get(&a.completed) &&
        !atomic_get(&b.completed);

    k_sem_give(&sem);

    int high_join = k_thread_join(&thread_b, K_MSEC(200));

    bool high_first =
        atomic_get(&b.completed) &&
        !atomic_get(&a.completed);

    k_sem_give(&sem);

    int low_join = k_thread_join(&thread_a, K_MSEC(200));

    printk("OBS,TC-SEM-05,both_waiting=%d,high_first=%d,high_order=%d,low_order=%d,high_ret=%d,low_ret=%d,high_join=%d,low_join=%d\n",
           both_waiting, high_first,
           b.order, a.order, b.ret, a.ret,
           high_join, low_join);

    report("TC-SEM-05", "ZEP-SRS-5-14",
           both_waiting && high_first &&
           b.order == 1 && a.order == 2 &&
           b.ret == 0 && a.ret == 0 &&
           high_join == 0 && low_join == 0);

    if (high_join != 0) {
        k_thread_abort(&thread_b);
    }

    if (low_join != 0) {
        k_thread_abort(&thread_a);
    }
}

int main(void)
{
    printk("BEGIN,SEMAPHORE_VERIFICATION\n");

    test_acquisition();
    test_blocking();
    test_timeout();
    test_no_wait();
    test_priority();

    printk("SUMMARY,passed=%d,failed=%d,total=%d\n",
           passed, failed, passed + failed);

    nsi_exit(failed == 0 ? 0 : 1);

    return 0;
}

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
static struct k_mutex mutex;

static atomic_t active;
static atomic_t resource;
static atomic_t overlap;
static atomic_t sequence;

static int passed;
static int failed;

enum mode {
    NORMAL,
    TIMEOUT,
    INVALID_UNLOCK
};

struct worker {
    enum mode mode;
    atomic_t entered;
    atomic_t acquired;
    int ret;
    int unlock_ret;
    int probe_ret;
    int order;
    uint32_t elapsed;
};

static struct worker a;
static struct worker b;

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

static void reset(struct worker *w, enum mode mode)
{
    *w = (struct worker){0};
    w->mode = mode;
    w->ret = -999;
    w->unlock_ret = -999;
    w->probe_ret = -999;
}

static void worker_entry(void *p1, void *p2, void *p3)
{
    struct worker *w = p1;

    ARG_UNUSED(p2);
    ARG_UNUSED(p3);

    atomic_set(&w->entered, 1);

    if (w->mode == INVALID_UNLOCK) {
        w->unlock_ret = k_mutex_unlock(&mutex);
        w->probe_ret = k_mutex_lock(&mutex, K_NO_WAIT);

        if (w->probe_ret == 0) {
            k_mutex_unlock(&mutex);
        }

        return;
    }

    uint32_t start = k_uptime_get_32();

    w->ret = k_mutex_lock(
        &mutex,
        w->mode == TIMEOUT ? K_MSEC(100) : K_FOREVER
    );

    w->elapsed = k_uptime_get_32() - start;

    if (w->ret == 0) {
        atomic_set(&w->acquired, 1);
        w->order = atomic_inc(&sequence) + 1;

        if (atomic_inc(&active) != 0) {
            atomic_set(&overlap, 1);
        }

        atomic_inc(&resource);

        k_sleep(K_MSEC(10));

        atomic_dec(&active);
        w->unlock_ret = k_mutex_unlock(&mutex);
    }
}

static void start_a(int priority)
{
    k_thread_create(&thread_a, stack_a,
                    K_THREAD_STACK_SIZEOF(stack_a),
                    worker_entry, &a, NULL, NULL,
                    priority, 0, K_NO_WAIT);
}

static void start_b(int priority)
{
    k_thread_create(&thread_b, stack_b,
                    K_THREAD_STACK_SIZEOF(stack_b),
                    worker_entry, &b, NULL, NULL,
                    priority, 0, K_NO_WAIT);
}

static int join_worker(struct k_thread *thread)
{
    int ret = k_thread_join(thread, K_MSEC(300));

    if (ret != 0) {
        printk("ERROR,thread_join=%d\n", ret);
        nsi_exit(2);
    }

    return ret;
}

static void init_test(void)
{
    k_mutex_init(&mutex);

    atomic_set(&active, 0);
    atomic_set(&resource, 0);
    atomic_set(&overlap, 0);
    atomic_set(&sequence, 0);
}

static void test_exclusion_and_blocking(void)
{
    init_test();
    reset(&a, NORMAL);

    int owner_lock = k_mutex_lock(&mutex, K_FOREVER);

    atomic_set(&active, 1);
    atomic_set(&resource, 1);

    start_a(1);

    k_sleep(K_MSEC(30));

    bool entered = atomic_get(&a.entered) == 1;
    bool before = atomic_get(&a.acquired) == 1;
    int resource_before = atomic_get(&resource);

    atomic_set(&active, 0);

    int owner_unlock = k_mutex_unlock(&mutex);

    int joined = join_worker(&thread_a);

    bool after = atomic_get(&a.acquired) == 1;
    int resource_after = atomic_get(&resource);
    int collision = atomic_get(&overlap);

    printk("OBS,TC-MTX-01,resource_before=%d,resource_after=%d,overlap=%d\n",
           resource_before, resource_after, collision);

    report("TC-MTX-01", "ZEP-SRS-6-1",
           owner_lock == 0 && owner_unlock == 0 &&
           !before && after && a.ret == 0 &&
           a.unlock_ret == 0 && resource_before == 1 &&
           resource_after == 2 && collision == 0);

    printk("OBS,TC-MTX-02,entered=%d,before=%d,after=%d,ret=%d,wait_ms=%u,join=%d\n",
           entered, before, after, a.ret,
           a.elapsed, joined);

    report("TC-MTX-02", "ZEP-SRS-6-6",
           owner_lock == 0 && owner_unlock == 0 &&
           entered && !before && after &&
           a.ret == 0 && joined == 0);
}

static void test_timeout(void)
{
    init_test();
    reset(&a, TIMEOUT);

    int owner_lock = k_mutex_lock(&mutex, K_FOREVER);

    start_a(1);

    k_sleep(K_MSEC(150));

    int joined = join_worker(&thread_a);
    int owner_unlock = k_mutex_unlock(&mutex);

    printk("OBS,TC-MTX-03,requested_ms=100,elapsed_ms=%u,ret=%d,acquired=%d\n",
           a.elapsed, a.ret,
           (int)atomic_get(&a.acquired));

    report("TC-MTX-03", "ZEP-SRS-6-8",
           owner_lock == 0 && owner_unlock == 0 &&
           joined == 0 && a.ret == -EAGAIN &&
           a.elapsed >= 100 &&
           !atomic_get(&a.acquired));
}

static void test_non_owner_unlock(void)
{
    init_test();
    reset(&a, INVALID_UNLOCK);

    int owner_lock = k_mutex_lock(&mutex, K_FOREVER);

    start_a(1);
    int joined = join_worker(&thread_a);

    int owner_unlock = k_mutex_unlock(&mutex);

    printk("OBS,TC-MTX-04,nonowner_unlock=%d,lock_probe=%d,owner_unlock=%d\n",
           a.unlock_ret, a.probe_ret, owner_unlock);

    report("TC-MTX-04", "ZEP-SRS-6-11",
           owner_lock == 0 && joined == 0 &&
           a.unlock_ret == -EPERM &&
           a.probe_ret == -EBUSY &&
           owner_unlock == 0);
}

static void test_priority_inheritance(void)
{
    init_test();
    reset(&a, NORMAL);
    reset(&b, NORMAL);

    int original = k_thread_priority_get(k_current_get());

    int owner_lock = k_mutex_lock(&mutex, K_FOREVER);

    /* First waiter: priority 3. */
    start_a(3);

    k_sleep(K_MSEC(20));

    int inherited_1 =
        k_thread_priority_get(k_current_get());

    /* Second waiter: higher priority 1. */
    start_b(1);

    k_sleep(K_MSEC(20));

    int inherited_2 =
        k_thread_priority_get(k_current_get());

    bool both_waiting =
        atomic_get(&a.entered) &&
        atomic_get(&b.entered) &&
        !atomic_get(&a.acquired) &&
        !atomic_get(&b.acquired);

    k_sleep(K_MSEC(20));

    int inherited_held =
        k_thread_priority_get(k_current_get());

    int owner_unlock = k_mutex_unlock(&mutex);

    int restored =
        k_thread_priority_get(k_current_get());

    int high_join = join_worker(&thread_b);
    int low_join = join_worker(&thread_a);

    printk("OBS,TC-MTX-05,original=%d,first_inherited=%d,second_inherited=%d,held=%d,restored=%d,both_waiting=%d,high_order=%d,low_order=%d\n",
           original, inherited_1, inherited_2,
           inherited_held, restored, both_waiting,
           b.order, a.order);

    report("TC-MTX-05", "ZEP-SRS-6-12",
           owner_lock == 0 && owner_unlock == 0 &&
           original == 5 &&
           inherited_1 == 3 &&
           inherited_2 == 1 &&
           inherited_held == 1 &&
           restored == original &&
           both_waiting &&
           b.order == 1 && a.order == 2 &&
           a.ret == 0 && b.ret == 0 &&
           high_join == 0 && low_join == 0);
}

int main(void)
{
    printk("BEGIN,MUTEX_VERIFICATION\n");

    test_exclusion_and_blocking();
    test_timeout();
    test_non_owner_unlock();
    test_priority_inheritance();

    printk("SUMMARY,passed=%d,failed=%d,total=%d\n",
           passed, failed, passed + failed);

    nsi_exit(failed == 0 ? 0 : 1);

    return 0;
}

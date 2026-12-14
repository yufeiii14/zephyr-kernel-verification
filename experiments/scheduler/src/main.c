/* SPDX-License-Identifier: Apache-2.0 */

#include <zephyr/kernel.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/printk.h>
#include <stdbool.h>

extern void nsi_exit(int status);

K_THREAD_STACK_DEFINE(stack_a, 4096);
K_THREAD_STACK_DEFINE(stack_b, 4096);
K_THREAD_STACK_DEFINE(stack_c, 4096);

static struct k_thread thread_a;
static struct k_thread thread_b;
static struct k_thread thread_c;

static struct k_sem gate;
static atomic_t sequence;

static int passed;
static int failed;

struct worker {
    struct k_thread *thread;
    bool wait_gate;
    atomic_t entered;
    atomic_t completed;
    int ret;
    int order;
    bool correct_current;
};

static struct worker a;
static struct worker b;
static struct worker c;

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

static void worker_entry(void *p1, void *p2, void *p3)
{
    struct worker *w = p1;

    ARG_UNUSED(p2);
    ARG_UNUSED(p3);

    atomic_set(&w->entered, 1);

    if (w->wait_gate) {
        w->ret = k_sem_take(&gate, K_FOREVER);
    }

    w->correct_current =
        k_current_get() == w->thread;

    w->order = atomic_inc(&sequence) + 1;

    atomic_set(&w->completed, 1);
}

static void create_worker(struct worker *w,
                          struct k_thread *thread,
                          k_thread_stack_t *stack,
                          size_t size,
                          int priority,
                          bool wait_gate)
{
    *w = (struct worker){0};

    w->thread = thread;
    w->wait_gate = wait_gate;
    w->ret = wait_gate ? -999 : 0;

    k_thread_create(thread, stack, size,
                    worker_entry, w, NULL, NULL,
                    priority, 0, K_FOREVER);
}

static void create_a(int priority, bool wait)
{
    create_worker(&a, &thread_a, stack_a,
                  K_THREAD_STACK_SIZEOF(stack_a),
                  priority, wait);
}

static void create_b(int priority, bool wait)
{
    create_worker(&b, &thread_b, stack_b,
                  K_THREAD_STACK_SIZEOF(stack_b),
                  priority, wait);
}

static void create_c(int priority, bool wait)
{
    create_worker(&c, &thread_c, stack_c,
                  K_THREAD_STACK_SIZEOF(stack_c),
                  priority, wait);
}

static void join_worker(struct k_thread *thread)
{
    int ret = k_thread_join(thread, K_MSEC(300));

    if (ret != 0) {
        printk("ERROR,thread_join=%d\n", ret);
        nsi_exit(2);
    }
}

static void init_test(void)
{
    k_sem_init(&gate, 0, 1);
    atomic_set(&sequence, 0);
}

static void test_event_ready(void)
{
    init_test();

    /* Worker is lower priority than main. */
    create_a(6, true);
    k_thread_start(&thread_a);

    k_sleep(K_MSEC(20));

    bool entered = atomic_get(&a.entered) == 1;
    bool before = atomic_get(&a.completed) == 1;

    k_sem_give(&gate);

    bool immediate = atomic_get(&a.completed) == 1;

    join_worker(&thread_a);

    bool after = atomic_get(&a.completed) == 1;

    printk("OBS,TC-SCH-01,entered=%d,before_event=%d,immediate=%d,after_schedule=%d,ret=%d,current_ok=%d\n",
           entered, before, immediate,
           after, a.ret, a.correct_current);

    report("TC-SCH-01", "ZEP-SRS-2-4",
           entered && !before && !immediate &&
           after && a.ret == 0 &&
           a.correct_current);
}

static void test_numeric_priority(void)
{
    init_test();

    create_a(4, false);
    create_b(1, false);

    k_sched_lock();

    k_thread_start(&thread_a);
    k_thread_start(&thread_b);

    bool neither_ran =
        !atomic_get(&a.entered) &&
        !atomic_get(&b.entered);

    k_sched_unlock();

    join_worker(&thread_a);
    join_worker(&thread_b);

    printk("OBS,TC-SCH-02,ready_before_run=%d,priority_a=4,priority_b=1,order_a=%d,order_b=%d\n",
           neither_ran, a.order, b.order);

    report("TC-SCH-02", "ZEP-SRS-2-8",
           neither_ran &&
           b.order == 1 && a.order == 2 &&
           a.correct_current &&
           b.correct_current);
}

static void test_preemption(void)
{
    init_test();

    /* Worker has higher priority than main. */
    create_a(1, true);
    k_thread_start(&thread_a);

    k_sleep(K_MSEC(20));

    bool waiting =
        atomic_get(&a.entered) &&
        !atomic_get(&a.completed);

    int main_before =
        atomic_inc(&sequence) + 1;

    k_sem_give(&gate);

    /* No sleep or yield between give and this marker. */
    int main_after =
        atomic_inc(&sequence) + 1;

    bool completed_on_return =
        atomic_get(&a.completed) == 1;

    join_worker(&thread_a);

    printk("OBS,TC-SCH-03,waiting=%d,main_before=%d,high_thread=%d,main_after=%d,completed_on_return=%d\n",
           waiting, main_before, a.order,
           main_after, completed_on_return);

    report("TC-SCH-03", "ZEP-SRS-2-9",
           waiting &&
           main_before == 1 &&
           a.order == 2 &&
           main_after == 3 &&
           completed_on_return &&
           a.ret == 0 &&
           a.correct_current);
}

static void test_highest_ready(void)
{
    init_test();

    create_a(4, false);
    create_b(2, false);
    create_c(1, false);

    k_sched_lock();

    k_thread_start(&thread_a);
    k_thread_start(&thread_b);
    k_thread_start(&thread_c);

    bool none_ran =
        !atomic_get(&a.entered) &&
        !atomic_get(&b.entered) &&
        !atomic_get(&c.entered);

    k_sched_unlock();

    join_worker(&thread_a);
    join_worker(&thread_b);
    join_worker(&thread_c);

    printk("OBS,TC-SCH-04,ready_before_run=%d,priority_a=4,priority_b=2,priority_c=1,order_a=%d,order_b=%d,order_c=%d\n",
           none_ran, a.order, b.order, c.order);

    report("TC-SCH-04", "ZEP-SRS-2-12",
           none_ran &&
           c.order == 1 &&
           b.order == 2 &&
           a.order == 3 &&
           a.correct_current &&
           b.correct_current &&
           c.correct_current);
}

static void test_equal_priority(void)
{
    init_test();

    create_a(2, false);
    create_b(2, false);
    create_c(2, false);

    k_sched_lock();

    /* Ready order deliberately differs from creation order. */
    k_thread_start(&thread_b);
    k_thread_start(&thread_c);
    k_thread_start(&thread_a);

    bool none_ran =
        !atomic_get(&a.entered) &&
        !atomic_get(&b.entered) &&
        !atomic_get(&c.entered);

    k_sched_unlock();

    join_worker(&thread_a);
    join_worker(&thread_b);
    join_worker(&thread_c);

    printk("OBS,TC-SCH-05,ready_before_run=%d,priority=2,ready_sequence=B-C-A,order_a=%d,order_b=%d,order_c=%d\n",
           none_ran, a.order, b.order, c.order);

    report("TC-SCH-05", "ZEP-SRS-2-13",
           none_ran &&
           b.order == 1 &&
           c.order == 2 &&
           a.order == 3 &&
           a.correct_current &&
           b.correct_current &&
           c.correct_current);
}

int main(void)
{
    printk("BEGIN,SCHEDULER_VERIFICATION\n");

    test_event_ready();
    test_numeric_priority();
    test_preemption();
    test_highest_ready();
    test_equal_priority();

    printk("SUMMARY,passed=%d,failed=%d,total=%d\n",
           passed, failed, passed + failed);

    nsi_exit(failed == 0 ? 0 : 1);

    return 0;
}

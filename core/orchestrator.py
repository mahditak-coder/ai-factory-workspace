"""P7-3 — Orchestrator: drives queued tasks with real agents (concurrency
starts at 1; P7-4 raises it to 2 behind a resource guard).

Lifecycle (always EXPLICIT — the orchestrator never auto-starts):
    POST /api/orchestrator/start {workers: 1|2}
    POST /api/orchestrator/stop
    GET  /api/orchestrator

Each worker loop:
  1. resource guard — refuse to claim while MemAvailable is under the floor
     (mobile-first; honest status reports the wait instead of thrashing);
  2. atomically claim the oldest queued task (core.tasks.claim_next);
  3. per-project lock — tasks for a busy project are released back untouched;
  4. execute: requestcheck gate (P6-3) → factory.generate (agent
     instructions + model override) → wait for the model →
     factory.testrun_combined (EXACT P6-1 gate) → ONE functional fix round
     (P6 semantics) → finish/fail with the real report.

Only the ONE shared OpenCode server is used (agent = one OC session).
"""

import logging
import threading
import time

from core.opencode_bridge import OcError, state as oc_state
from core import paths, tasks, factory

log = logging.getLogger("ai-factory.orchestrator")

MIN_AVAIL_MB = 450          # never claim below this MemAvailable
TASK_TIMEOUT_S = 480        # model wait ceiling per turn
FIX_WAIT_S = 300            # model wait ceiling for the fix round

_reg_lock = threading.RLock()   # P7-3 fix: reentrant — start()/status() nest
_stop_event = threading.Event()
_threads: list[threading.Thread] = []
_worker_ids: list[str] = []
_started_at: float | None = None

_project_locks: dict[str, threading.Lock] = {}
_project_locks_guard = threading.Lock()


def _mem_available_mb() -> float:
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return -1.0            # unknown → do not block, but report honestly


def _project_lock(project: str) -> threading.Lock:
    with _project_locks_guard:
        if project not in _project_locks:
            _project_locks[project] = threading.Lock()
        return _project_locks[project]


def running() -> bool:
    with _reg_lock:
        return bool(_threads) and any(t.is_alive() for t in _threads)


def status() -> dict:
    with _reg_lock:
        workers = [{"id": wid, "alive": t.is_alive()}
                   for wid, t in zip(_worker_ids, _threads)]
    mem = _mem_available_mb()
    return {"running": running(), "workers": workers,
            "started": _started_at,
            "queue": tasks.stats(),
            "memory_available_mb": round(mem, 1) if mem >= 0 else None,
            "min_required_mb": MIN_AVAIL_MB}


def start(workers: int = 1) -> dict:
    workers = max(1, min(int(workers), 2))          # mobile ceiling: 2
    if running():                                    # fast path, no nesting
        return {"ok": True, "already_running": True, **status()}
    with _reg_lock:
        if running():                                # double-checked
            return {"ok": True, "already_running": True, **status()}
        _stop_event.clear()
        _threads.clear()
        _worker_ids.clear()
        # honest recovery first: orphaned tasks from a previous process
        recovered = tasks.recover_orphans()
        for n in range(1, workers + 1):
            wid = f"w{n}"
            th = threading.Thread(target=_worker, args=(wid,),
                                  daemon=True, name=f"orch-{wid}")
            th.start()
            _threads.append(th)
            _worker_ids.append(wid)
        _started_at = time.time()
        log.info("orchestrator started with %d worker(s), recovered=%d",
                 workers, len(recovered))
        return {"ok": True, "recovered": len(recovered), **status()}


def stop() -> dict:
    with _reg_lock:
        _stop_event.set()
    return {"ok": True, "stopping": True, **status()}


# ------------------------------------------------------------------ worker ---

def _worker(worker_id: str) -> None:
    log.info("worker %s looping", worker_id)
    while not _stop_event.is_set():
        mem = _mem_available_mb()
        if mem >= 0 and mem < MIN_AVAIL_MB:
            log.warning("worker %s: low memory (%.0fMB) — waiting", worker_id, mem)
            _stop_event.wait(5.0)
            continue
        # P7-4: skip BEFORE claiming when the oldest queued task belongs to a
        # project another worker is executing — the task stays queued with
        # attempts untouched, and no claim/release churn happens.
        try:
            nxt = tasks.peek_next_queued()
        except Exception as exc:  # noqa: BLE001
            log.exception("peek failed: %s", exc)
            nxt = None
        if nxt and _project_lock(nxt["project"]).locked():
            _stop_event.wait(2.0)
            continue
        try:
            task = tasks.claim_next(worker_id)
        except Exception as exc:  # noqa: BLE001
            log.exception("claim failed: %s", exc)
            _stop_event.wait(2.0)
            continue
        if not task:
            _stop_event.wait(2.0)
            continue
        lock = _project_lock(task["project"])
        if not lock.acquire(blocking=False):
            # rare race between peek and claim — give back gracefully
            tasks.release_task(task["id"],
                               "پروژه هم‌اکنون توسط کارگر دیگر مشغول است")
            _stop_event.wait(1.0)
            continue
        try:
            _execute(task, worker_id)
        except Exception as exc:  # noqa: BLE001  (worker must never die)
            log.exception("task %s crashed", task["id"])
            try:
                tasks.fail_task(task["id"], f"خطای orchestrator: {exc}")
            except Exception:  # noqa: BLE001
                pass
        finally:
            lock.release()
    log.info("worker %s stopped", worker_id)


def _wait_idle(session_id: str, timeout: float) -> bool:
    """Wait until the model turn of this FRESH session really ends.
    Returns False on model-side failure or timeout (never fakes success)."""
    deadline = time.time() + timeout
    seen_busy = False
    while time.time() < deadline:
        if _stop_event.is_set():
            return False
        try:
            st = oc_state(session_id)
        except OcError:
            return False
        if st.get("running"):
            seen_busy = True
        elif seen_busy:
            if st.get("last_error"):
                log.warning("session %s model error: %s", session_id,
                            st["last_error"])
                return False
            return st.get("outcome") != "failed"
        elif st.get("last_error"):
            return False            # failed before ever going busy
        time.sleep(3.0)
    return False


def _model_failure_reason(session_id: str) -> str:
    """Honest root cause for a failed turn — surfaced into the task record
    (e.g. provider free-limit with retry_after, model errors, timeouts)."""
    try:
        st = oc_state(session_id)
    except OcError:
        return "پاسخ مدل قابل پیگیری نبود (نشست در دسترس نیست)"
    err = st.get("last_error") or {}
    if err:
        msg = str(err.get("message") or err)
        after = err.get("retry_after_ms")
        extra = f" (retry_after_ms={after})" if after else ""
        return f"خطای مدل: {msg[:300]}{extra}"
    return "مدل در سقف زمانی تمام نکرد (بدون خطای مدل ثبت‌شده)"


def _combined_testrun(project: str) -> dict:
    return factory.testrun_combined(project)


def _execute(task: dict, worker_id: str) -> None:
    from core import agents as agentsmod, requestcheck
    from core import memory as memorymod
    tid, project = task["id"], task["project"]
    goal = task["goal"]
    agent_name = task["agent"]

    # AF-18 — integrated request→delivery pipeline: delegate to the
    # pipeline state machine (same queue, same worker, same locks).
    if task.get("kind") == "pipeline":
        from core import pipeline
        try:
            pipeline.execute(task, worker_id)
        except Exception:  # noqa: BLE001 — execute is already defensive
            log.exception("pipeline task %s escaped execute()", tid)
            try:
                tasks.fail_task(tid, "خطای داخلی خط لوله — بازبینی لاگ",
                                retry=False)
            except Exception:  # noqa: BLE001
                log.exception("pipeline fail_task also failed")
        return

    t0 = time.time()
    t0 = time.time()
    log.info("worker %s executing task %s (project=%s agent=%s)",
             worker_id, tid, project, agent_name)

    # terminal-failure bookkeeping helper: bump agent perf ONLY when the
    # task really ends failed (requeued attempts are not terminal)
    def _fail(err: str, retry: bool = True, result: dict | None = None):
        t = tasks.fail_task(tid, err, retry=retry, result=result)
        if t["state"] == "failed":
            memorymod.bump_agent(agent_name, ok=False,
                                 duration_s=round(time.time() - t0, 1),
                                 error=err, project=project)
        return t

    try:
        agent = agentsmod.get_agent(agent_name)
    except agentsmod.AgentError as exc:
        _fail(f"عامل نامعتبر: {exc.message}", retry=False)
        return
    if not agent.get("enabled"):
        _fail(f"عامل «{agent_name}» غیرفعال است", retry=False)
        return

    # P8-4: agents may declare allowed project types (schema field existed
    # since P7-1 but was never enforced) — declared scope is now REAL: an
    # out-of-scope task fails fast, without burning a model turn.
    allowed = agent.get("allowed_types")
    if allowed:
        ptype = factory.read_meta(paths.project_dir(project)).get("type", "")
        if ptype not in allowed:
            _fail(f"عامل «{agent_name}» برای نوع «{ptype}» مجاز نیست "
                  f"(محدودهٔ عامل: {', '.join(allowed)})", retry=False)
            return

    # P6-3 gate: dangerous requests never reach the model (no retry).
    rc = requestcheck.analyze(goal)
    if not rc["allowed"]:
        factory.append_history(project, "task-rejected", rc["note"])
        _fail("درخواست خطرناک رد شد: " + rc["note"], retry=False)
        return

    factory.append_history(project, "task-start",
                           f"agent={agent_name} goal={goal[:150]}")
    composed = goal
    if (agent.get("instructions") or "").strip():
        composed = (agent["instructions"].strip()
                    + "\n\nدرخواست کاربر: " + goal)
    model = agentsmod.resolve_model(agent) or None
    try:
        res = factory.generate(project, composed, model=model, agent=agent_name)
    except OcError as exc:
        _fail(f"تولید ناموفق: {exc.message}")
        return
    sid = res["session_id"]

    if not _wait_idle(sid, TASK_TIMEOUT_S):
        _fail(_model_failure_reason(sid), result={"session_id": sid})
        return

    rep = _combined_testrun(project)
    cycles = 1
    if rep.get("ran") and not rep.get("ok"):
        errors = (rep.get("contract") or {}).get("errors") or []
        if errors:
            log.info("task %s: acceptance red — one functional fix round", tid)
            try:
                fx = factory.fix_request(project, errors, cycle_no=2,
                                         agent=agent_name)
            except OcError as exc:
                _fail(f"دور اصلاح ناموفق: {exc.message}",
                      result={"session_id": sid, "cycles": cycles,
                              "testrun": rep})
                return
            if not _wait_idle(fx["session_id"], FIX_WAIT_S):
                _fail(_model_failure_reason(fx["session_id"]),
                      result={"session_id": sid, "cycles": cycles,
                              "testrun": rep})
                return
            rep = _combined_testrun(project)
            cycles = 2

    result = {"session_id": sid, "agent": agent_name, "cycles": cycles,
              "testrun": rep,
              "duration_s": round(time.time() - t0, 1)}
    if rep.get("ran") and rep.get("ok"):
        tasks.finish_task(tid, result)
        memorymod.bump_agent(agent_name, ok=True,
                             duration_s=result["duration_s"],
                             project=project)
        factory.append_history(project, "task-done",
                               f"agent={agent_name} cycles={cycles} "
                               f"duration={result['duration_s']}s")
        log.info("task %s DONE green (cycles=%s)", tid, cycles)
    else:
        note = rep.get("note") or "پذیرش نهایی قرمز بود"
        errs = (rep.get("contract") or {}).get("errors") or []
        _fail(f"پذیرش نهایی قرمز — {note} "
              f"خطاها={[e.get('kind') for e in errs[:5]]}",
              result=result)
        factory.append_history(project, "task-failed",
                               f"cycles={cycles} note={note[:150]}")
        log.warning("task %s FAILED acceptance (cycles=%s)", tid, cycles)

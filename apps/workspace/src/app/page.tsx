import { connection } from "next/server";
import { cache, Suspense } from "react";

import { BackendStatus } from "@/components/BackendStatus";
import { TaskRoute } from "@/components/TaskRoute";
import { getBackendStatus } from "@/lib/backend";

import styles from "./page.module.css";

/** One check per request, shared by the header and the help notice. */
const currentStatus = cache(async () => {
  await connection();
  return getBackendStatus();
});

async function LiveBackendStatus() {
  return <BackendStatus status={await currentStatus()} />;
}

async function BackendHelp() {
  if ((await currentStatus()) === "connected") return null;
  return (
    <section className={styles.notice} aria-labelledby="backend-help">
      <h2 id="backend-help">Start the backend</h2>
      <p>
        In <code>services/api</code>, run <code>uv run python -m workforce_api</code>. Then select
        Check again.
      </p>
    </section>
  );
}

export default function WorkspacePage() {
  return (
    <>
      <header className={styles.header}>
        <p className={styles.name}>Developer workspace</p>
        <Suspense fallback={<BackendStatus status="checking" />}>
          <LiveBackendStatus />
        </Suspense>
      </header>
      <main className={styles.main}>
        <Suspense>
          <BackendHelp />
        </Suspense>
        <div className={styles.intro}>
          <h1>No tasks yet</h1>
          <p>
            You can’t send tasks from this version. When you can, each one will follow this route
            and stop twice for your decision.
          </p>
        </div>
        <TaskRoute />
        <p className={styles.footnote}>
          You will be able to cancel a task at any point before it is merged. Nothing is merged
          without your approval.
        </p>
      </main>
    </>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

import type { BackendStatus as Status } from "@/lib/backend";

import styles from "./BackendStatus.module.css";

const LABELS = {
  checking: "Checking backend",
  connected: "Backend connected",
  unreachable: "Backend not reachable",
} as const;

export function BackendStatus({ status }: { status: Status | "checking" }) {
  const router = useRouter();
  const [refreshing, startTransition] = useTransition();
  const shown = refreshing ? "checking" : status;

  return (
    <div className={styles.status}>
      <p className={styles.label} data-status={shown} role="status">
        {LABELS[shown]}
      </p>
      <button
        type="button"
        className={styles.button}
        disabled={shown === "checking"}
        onClick={() => startTransition(() => router.refresh())}
      >
        Check again
      </button>
    </div>
  );
}

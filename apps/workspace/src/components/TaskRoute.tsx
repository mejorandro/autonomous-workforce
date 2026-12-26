import { Fragment } from "react";

import styles from "./TaskRoute.module.css";

/** Follows the main path in docs/task-lifecycle.md. */
const LEGS = [
  {
    name: "Before the plan",
    stations: ["Submitted", "Prepare workspace", "Analyze", "Plan"],
    stop: {
      title: "You approve the plan",
      body: "Approve it, ask for changes, or reject it. No code changes until you decide.",
    },
  },
  {
    name: "Making the change",
    stations: ["Edit code", "Run checks", "Open pull request"],
    stop: {
      title: "You review the delivery",
      body: "See the diff and the check results, then approve, send it back, or reject it.",
    },
  },
  { name: "After your review", stations: ["Merge", "Completed"], stop: null },
] as const;

export function TaskRoute() {
  return (
    <ol className={styles.route}>
      {LEGS.map((leg) => (
        <Fragment key={leg.name}>
          <li className={styles.leg} style={{ flexGrow: leg.stations.length }}>
            <ol className={styles.stations} aria-label={leg.name}>
              {leg.stations.map((station) => (
                <li key={station} className={styles.station}>
                  {station}
                </li>
              ))}
            </ol>
          </li>
          {leg.stop && (
            <li className={styles.stop}>
              <strong className={styles.stopTitle}>{leg.stop.title}</strong>
              <span>{leg.stop.body}</span>
            </li>
          )}
        </Fragment>
      ))}
    </ol>
  );
}

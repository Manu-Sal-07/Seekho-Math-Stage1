const KEY = "seekho.student";

/** Join another device's student (after entering its code). */
export function adoptStudent(id: string): void {
  try {
    localStorage.setItem(KEY, id);
  } catch {
    /* storage blocked: this tab only */
  }
}

/** A random id made in this browser. No name, no account: it only links this student's sessions. */
export function studentId(): string {
  try {
    let id = localStorage.getItem(KEY);
    if (!id) {
      id = crypto.randomUUID();
      localStorage.setItem(KEY, id);
    }
    return id;
  } catch {
    return crypto.randomUUID(); // storage blocked: works, but nothing is remembered
  }
}

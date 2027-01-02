import type { QueuedMutation } from '../types'

/** A delete still inside its Undo time, kept so that closing or reloading the page does not drop it. */
export interface PendingDelete {
  concertId: string
  mutation: QueuedMutation
  due: number
}

const key = (scope?: string) => `encore-pending-deletes:${scope || 'library'}`

export function readPendingDeletes(scope?: string): PendingDelete[] {
  try {
    return JSON.parse(localStorage.getItem(key(scope)) || '[]') as PendingDelete[]
  } catch {
    return []
  }
}

function write(rows: PendingDelete[], scope?: string) {
  try {
    if (rows.length) localStorage.setItem(key(scope), JSON.stringify(rows))
    else localStorage.removeItem(key(scope))
  } catch {
    // Blocked storage only costs the protection against a reload.
  }
}

export const savePendingDelete = (row: PendingDelete, scope?: string) =>
  write([...readPendingDeletes(scope).filter((other) => other.concertId !== row.concertId), row], scope)

export const forgetPendingDelete = (concertId: string, scope?: string) =>
  write(readPendingDeletes(scope).filter((row) => row.concertId !== concertId), scope)

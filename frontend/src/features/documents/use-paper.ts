import { useSyncExternalStore } from 'react'

export const PAPERS = ['A4', 'A5'] as const
export type Paper = (typeof PAPERS)[number]

const STORAGE_KEY = 'bizledger.paper'
const listeners = new Set<() => void>()

const read = (): Paper => (localStorage.getItem(STORAGE_KEY) === 'A5' ? 'A5' : 'A4')

function choose(paper: Paper) {
  localStorage.setItem(STORAGE_KEY, paper)
  for (const listener of listeners) listener()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

/** The sheet this browser last chose. Every document on the page follows it. */
export function usePaper() {
  return [useSyncExternalStore(subscribe, read), choose] as const
}

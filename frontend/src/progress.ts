import type { Level } from './api';

export const SUPPORTED_LEVELS = [1, 2, 3, 4, 5] as const;
export const FINAL_LEVEL_ID = SUPPORTED_LEVELS[SUPPORTED_LEVELS.length - 1];
export type LevelId = typeof SUPPORTED_LEVELS[number];

export function resumeLevel(levels: Level[], gameComplete: boolean): Level | undefined {
  const available = levels.filter(level => level.available);
  if (gameComplete) return available.find(level => level.id === FINAL_LEVEL_ID);
  return available.find(level => !level.completed) ?? available[available.length - 1];
}

export function clearLegacyProgress(): void {
  try {
    localStorage.removeItem('robin-hoodie.progress.v1');
  } catch {
    // Older versions cached badges here. The current game only reads its signed session.
  }
}

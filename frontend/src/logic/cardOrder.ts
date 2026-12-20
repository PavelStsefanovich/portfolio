/** Pure pin-group card ordering helpers shared by Featured Repos and Field Notes. */

export interface OrderableCard {
  id: string;
  pinned: boolean;
}

export function moveCardInGroup<T extends OrderableCard>(
  items: readonly T[],
  sourceId: string,
  targetId: string
): T[] {
  if (sourceId === targetId) return [...items];
  const sourceIndex = items.findIndex((item) => item.id === sourceId);
  const targetIndex = items.findIndex((item) => item.id === targetId);
  if (sourceIndex === -1 || targetIndex === -1) return [...items];
  if (items[sourceIndex].pinned !== items[targetIndex].pinned) return [...items];

  const next = [...items];
  const [moved] = next.splice(sourceIndex, 1);
  next.splice(targetIndex, 0, moved);
  return next;
}

export function canNudgeInGroup<T extends OrderableCard>(
  items: readonly T[],
  id: string,
  direction: -1 | 1
): boolean {
  const index = items.findIndex((item) => item.id === id);
  if (index === -1) return false;
  const targetIndex = index + direction;
  if (targetIndex < 0 || targetIndex >= items.length) return false;
  return items[index].pinned === items[targetIndex].pinned;
}

export function nudgeCardInGroup<T extends OrderableCard>(
  items: readonly T[],
  id: string,
  direction: -1 | 1
): T[] {
  if (!canNudgeInGroup(items, id, direction)) return [...items];
  const index = items.findIndex((item) => item.id === id);
  return moveCardInGroup(items, id, items[index + direction].id);
}

export function haveSameOrder(
  a: readonly { id: string }[],
  b: readonly { id: string }[]
): boolean {
  if (a.length !== b.length) return false;
  return a.every((item, idx) => item.id === b[idx]?.id);
}

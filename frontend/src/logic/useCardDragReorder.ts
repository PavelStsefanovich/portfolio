import { useState, type DragEvent } from "react";
import { moveCardInGroup, type OrderableCard } from "./cardOrder";

export interface DragItemProps {
  draggable: boolean;
  onDragStart: (event: DragEvent<HTMLElement>) => void;
  onDragOver: (event: DragEvent<HTMLElement>) => void;
  onDragLeave: () => void;
  onDrop: (event: DragEvent<HTMLElement>) => void;
  onDragEnd: () => void;
}

interface UseCardDragReorderOptions<T extends OrderableCard> {
  items: readonly T[];
  enabled: boolean;
  onReorder: (nextItems: T[]) => void;
}

export function useCardDragReorder<T extends OrderableCard>({
  items,
  enabled,
  onReorder,
}: UseCardDragReorderOptions<T>) {
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const [dragOverId, setDragOverId] = useState<string | null>(null);

  const canDropOnto = (sourceId: string | null, targetId: string): boolean => {
    if (!enabled || !sourceId || sourceId === targetId) return false;
    const source = items.find((item) => item.id === sourceId);
    const target = items.find((item) => item.id === targetId);
    return Boolean(source && target && source.pinned === target.pinned);
  };

  const resetDrag = () => {
    setDraggingId(null);
    setDragOverId(null);
  };

  const getDragProps = (id: string): DragItemProps | undefined => {
    if (!enabled) return undefined;
    return {
      draggable: true,
      onDragStart: (event) => {
        setDraggingId(id);
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", id);
      },
      onDragOver: (event) => {
        if (!canDropOnto(draggingId, id)) return;
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
        if (dragOverId !== id) setDragOverId(id);
      },
      onDragLeave: () => {
        if (dragOverId === id) setDragOverId(null);
      },
      onDrop: (event) => {
        event.preventDefault();
        const sourceId = draggingId || event.dataTransfer.getData("text/plain");
        if (canDropOnto(sourceId, id)) {
          onReorder(moveCardInGroup(items, sourceId, id));
        }
        resetDrag();
      },
      onDragEnd: resetDrag,
    };
  };

  return { draggingId, dragOverId, getDragProps };
}

"use client";

import { useState } from "react";
import { closestCenter, DndContext, KeyboardSensor, PointerSensor, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { arrayMove, SortableContext, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical } from "lucide-react";
import { defaultLayout, VIEW_LABELS, widgetById, type LayoutItem } from "@/components/dashboard/widgets";
import { Button } from "@/components/ui/button";
import { Dialog, DialogBody, DialogFooter } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { cn } from "@/lib/utils";
import type { DashboardViewName } from "@/types/dashboard";

function Row({ item, onToggle }: { item: LayoutItem; onToggle: (visible: boolean) => void }) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, transition, isDragging } = useSortable({ id: item.id });
  const { title, help } = widgetById[item.id];
  const id = `widget-${item.id}`;
  return (
    <li ref={setNodeRef} style={{ transform: CSS.Translate.toString(transform), transition }} className={cn("flex items-center gap-2 rounded-lg border bg-card py-2 pl-1 pr-3", isDragging && "relative z-10 border-primary shadow-float")}>
      <button ref={setActivatorNodeRef} type="button" {...attributes} {...listeners} aria-label={`Move ${title}`} className="grid size-9 shrink-0 cursor-grab touch-none place-items-center rounded-md text-subtle hover:bg-raised active:cursor-grabbing"><GripVertical className="size-4" aria-hidden /></button>
      <label htmlFor={id} className={cn("min-w-0 flex-1", !item.visible && "opacity-60")}><span className="block font-medium leading-snug">{title}</span><span className="block text-sm text-subtle">{help}</span></label>
      <Switch id={id} checked={item.visible} onCheckedChange={onToggle} />
    </li>
  );
}

interface CustomizeSheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  view: DashboardViewName;
  layout: LayoutItem[];
  /** Both answer false when it wasn't saved, so the sheet stays open. */
  onSave: (layout: LayoutItem[]) => Promise<boolean>;
  onReset: () => Promise<boolean>;
}

function Editor({ view, layout, onSave, onReset, onOpenChange }: Omit<CustomizeSheetProps, "open">) {
  const [items, setItems] = useState(layout);
  const [saving, setSaving] = useState(false);
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 4 } }), useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }));
  const shown = items.filter((item) => item.visible).length;
  const isDefault = JSON.stringify(items) === JSON.stringify(defaultLayout(view));

  function onDragEnd({ active, over }: DragEndEvent) {
    if (!over || active.id === over.id) return;
    setItems((now) => arrayMove(now, now.findIndex((i) => i.id === active.id), now.findIndex((i) => i.id === over.id)));
  }

  async function run(action: () => Promise<boolean>) {
    setSaving(true);
    if (await action()) onOpenChange(false);
    else setSaving(false);
  }

  return (
    <>
      <DialogBody>
        <p className="mb-3 text-sm text-muted-foreground">Drag a widget to move it, or select its handle and use Space and the arrow keys. {shown} of {items.length} are shown.</p>
        <DndContext id="dashboard-widgets" sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
          <SortableContext items={items} strategy={verticalListSortingStrategy}>
            <ul className="grid gap-2">
              {items.map((item) => <Row key={item.id} item={item} onToggle={(visible) => setItems((now) => now.map((i) => (i.id === item.id ? { ...i, visible } : i)))} />)}
            </ul>
          </SortableContext>
        </DndContext>
      </DialogBody>
      <DialogFooter>
        <Button variant="ghost" className="mr-auto" disabled={saving || (isDefault && JSON.stringify(layout) === JSON.stringify(items))} onClick={() => void run(onReset)}>Reset to default</Button>
        <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
        <Button disabled={saving || !shown} onClick={() => void run(() => onSave(items))}>{saving ? "Saving" : "Save layout"}</Button>
      </DialogFooter>
    </>
  );
}

export function CustomizeSheet({ open, onOpenChange, view, ...props }: CustomizeSheetProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} kind="sheet-right" title="Customize dashboard" description={`${VIEW_LABELS[view]}. Only you see your changes.`}>
      {open && <Editor key={view} view={view} onOpenChange={onOpenChange} {...props} />}
    </Dialog>
  );
}

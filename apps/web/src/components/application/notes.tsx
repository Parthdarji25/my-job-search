import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api, byCursor } from "@/lib/api";
import { formatTime } from "@/lib/dates";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { Button } from "../ui/button";
import { TextArea } from "../ui/field";
import { MoreButton } from "../ui/more-button";
import { ErrorState, Skeleton } from "../ui/states";
import { appKey } from "./data";

export function Notes({ id }: { id: string }) {
  const key = [...appKey(id), "notes"];
  const path = { params: { path: { application_id: id } } };
  const [body, setBody] = useState("");
  const [editing, setEditing] = useState<{ id: string; body: string } | null>(null);
  const notes = useInfiniteQuery({
    queryKey: key,
    ...byCursor,
    queryFn: async ({ pageParam: cursor }) =>
      (await api.GET("/api/applications/{application_id}/notes", { params: { ...path.params, query: { cursor } } })).data!,
  });
  const add = useAction((text: string) => api.POST("/api/applications/{application_id}/notes", { ...path, body: { body: text } }), {
    refresh: [key],
  });
  const save = useAction(
    (note: { id: string; body: string }) =>
      api.PUT("/api/notes/{note_id}", { params: { path: { note_id: note.id } }, body: { body: note.body } }),
    { refresh: [key], done: () => setEditing(null) },
  );
  const remove = useAction(
    (note: { id: string; body: string }) => api.DELETE("/api/notes/{note_id}", { params: { path: { note_id: note.id } } }),
    {
      refresh: [key],
      done: (_, note) => toast("The note was deleted.", { action: { label: "Undo", run: () => add.mutate(note.body) } }),
    },
  );
  return (
    <div className="grid max-w-prose gap-6">
      <form
        className="grid gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          add.mutate(body, { onSuccess: () => setBody("") });
        }}
      >
        <TextArea label="New note" required maxLength={20_000} value={body} onChange={(e) => setBody(e.target.value)} />
        <Button type="submit" look="main" className="justify-self-start" disabled={add.isPending}>
          Save note
        </Button>
      </form>
      {notes.isPending && <Skeleton className="h-20" />}
      {notes.isError && <ErrorState error={notes.error} onRetry={() => void notes.refetch()} />}
      <ul className="grid">
        {notes.data?.pages.flatMap((p) => p.items).map((note) => (
          <li key={note.id} className="grid gap-1 border-t border-line py-3">
            {editing?.id === note.id ? (
              <form
                className="grid gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  save.mutate(editing);
                }}
              >
                <TextArea label="Edit note" required value={editing.body} onChange={(e) => setEditing({ ...editing, body: e.target.value })} />
                <div className="flex gap-2">
                  <Button type="submit" disabled={save.isPending}>
                    Save changes
                  </Button>
                  <Button look="quiet" onClick={() => setEditing(null)}>
                    Cancel
                  </Button>
                </div>
              </form>
            ) : (
              <>
                <p className="whitespace-pre-wrap" dir="auto">
                  {note.body}
                </p>
                <div className="flex items-center gap-1 text-small text-muted">
                  <span className="flex-1">{formatTime(note.created_at)}</span>
                  <Button look="quiet" onClick={() => setEditing({ id: note.id, body: note.body })}>
                    Edit
                  </Button>
                  <Button look="quiet" onClick={() => remove.mutate(note)}>
                    Delete
                  </Button>
                </div>
              </>
            )}
          </li>
        ))}
      </ul>
      <MoreButton list={notes} />
    </div>
  );
}

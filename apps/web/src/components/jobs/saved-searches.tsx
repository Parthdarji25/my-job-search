import { MoreHorizontal } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { activeFilters, describeFilters, fromSaved, type JobFilters, toQuery, useSavedSearches, writeJobFilters } from "@/lib/jobs";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { TextField } from "../ui/field";
import { Menu, MenuItem } from "../ui/menu";

const KEY = ["saved-searches"];
export const newText = (count: number) => (count >= 100 ? "99+ new" : `${count} new`);

/** Saved searches with what is new in each, and the button that saves the filters on screen. */
export function SavedSearches({ base, filters, openId }: { base: string; filters: JobFilters; openId: string | null }) {
  const router = useRouter();
  const saved = useSavedSearches();
  const [naming, setNaming] = useState<"new" | "rename" | null>(null);
  const open = saved.data?.find((s) => s.id === openId);
  const path = (id: string) => ({ params: { path: { search_id: id } } });
  const body = (name: string) => ({ name, filters: toQuery(filters) as never });

  const { mutate: markSeen } = useAction((id: string) => api.POST("/api/saved-searches/{search_id}/seen", path(id)), { refresh: [KEY] });
  const unseen = open && open.new_jobs > 0 ? open.id : null;
  useEffect(() => {
    if (unseen) markSeen(unseen);
  }, [unseen, markSeen]);
  const create = useAction((name: string) => api.POST("/api/saved-searches", { body: body(name) }), {
    refresh: [KEY],
    quiet: true,
    done: ({ data }) => {
      setNaming(null);
      toast("Search saved. New jobs that fit will show here and on Home.");
      router.replace(`${base}?${writeJobFilters(filters, data!.id)}`, { scroll: false });
    },
  });
  const update = useAction((name: string) => api.PUT("/api/saved-searches/{search_id}", { ...path(open!.id), body: body(name) }), {
    refresh: [KEY],
    done: () => {
      setNaming(null);
      toast("Search updated.");
    },
  });
  const restore = useAction((search: { name: string; filters: JobFilters }) => api.POST("/api/saved-searches", { body: { name: search.name, filters: toQuery(search.filters) as never } }), { refresh: [KEY] });
  const remove = useAction((id: string) => api.DELETE("/api/saved-searches/{search_id}", path(id)), {
    refresh: [KEY],
    done: (_, id) => {
      const gone = saved.data?.find((s) => s.id === id);
      toast("Search deleted.", gone && { action: { label: "Undo", run: () => restore.mutate({ name: gone.name, filters: fromSaved(gone.filters) }) } });
      router.replace(`${base}?${writeJobFilters(filters)}`, { scroll: false });
    },
  });

  const changed = open && writeJobFilters(fromSaved(open.filters)) !== writeJobFilters(filters);
  const canSave = !open && activeFilters(filters).length > 0;
  if (!saved.data?.length && !canSave) return null;
  return (
    <div className="flex items-center gap-1">
      {Boolean(saved.data?.length) && (
        <ul aria-label="Saved searches" className="flex min-w-0 flex-1 gap-1 overflow-x-auto">
          {saved.data!.map((search) => (
            <li key={search.id} className="shrink-0">
              <Link
                href={`${base}?${writeJobFilters(fromSaved(search.filters), search.id)}`}
                aria-current={search.id === openId ? "true" : undefined}
                className="flex min-h-11 max-w-56 items-center gap-2 rounded-control border border-line px-3 text-small hover:bg-surface aria-[current]:border-field-line aria-[current]:bg-surface aria-[current]:font-medium lg:min-h-8"
              >
                <span className="truncate" dir="auto">
                  {search.name}
                </span>
                {search.new_jobs > 0 && <span className="shrink-0 font-medium text-accent">{newText(search.new_jobs)}</span>}
              </Link>
            </li>
          ))}
        </ul>
      )}
      {canSave && (
        <Button look="quiet" className={saved.data?.length ? "" : "-ml-4"} onClick={() => setNaming("new")}>
          Save this search
        </Button>
      )}
      {open && (
        <Menu
          trigger={
            <Button look="quiet" shape="icon" aria-label={`Options for ${open.name}`}>
              <MoreHorizontal aria-hidden />
            </Button>
          }
        >
          {changed && <MenuItem onSelect={() => update.mutate(open.name)}>Keep these filters</MenuItem>}
          <MenuItem onSelect={() => setNaming("rename")}>Rename</MenuItem>
          <MenuItem danger onSelect={() => remove.mutate(open.id)}>
            Delete search
          </MenuItem>
        </Menu>
      )}
      <Dialog open={naming !== null} onOpenChange={() => setNaming(null)} title={naming === "rename" ? "Rename search" : "Save this search"}>
        <form
          className="grid gap-4 px-4 pb-4 md:px-6 md:pb-6"
          onSubmit={(event) => {
            event.preventDefault();
            const name = String(new FormData(event.currentTarget).get("name")).trim();
            if (naming === "rename") update.mutate(name);
            else create.mutate(name);
          }}
        >
          <TextField
            data-first
            label="Name"
            name="name"
            required
            maxLength={120}
            defaultValue={naming === "rename" ? open?.name : describeFilters(filters)}
            error={create.error?.message}
          />
          <Button type="submit" look="main" className="justify-self-end" disabled={create.isPending || update.isPending}>
            Save
          </Button>
        </form>
      </Dialog>
    </div>
  );
}

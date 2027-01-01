import { Button } from "./button";

interface List {
  hasNextPage: boolean;
  isFetchingNextPage: boolean;
  fetchNextPage: () => unknown;
}

/** Loads the next page of a list, and disappears at its end. */
export function MoreButton({ list }: { list: List }) {
  if (!list.hasNextPage) return null;
  return (
    <Button className="justify-self-start" disabled={list.isFetchingNextPage} onClick={() => list.fetchNextPage()}>
      {list.isFetchingNextPage ? "Loading" : "Show more"}
    </Button>
  );
}

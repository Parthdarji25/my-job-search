import { Bot, BriefcaseBusiness, ChartNoAxesColumn, ClipboardCheck, House, KanbanSquare, MessagesSquare, Rows3, Settings } from "lucide-react";

/** Every signed-in destination, used by the sidebar, the phone menu and the command menu. */
export const PLACES = [
  { href: "/home", label: "Home", icon: House },
  { href: "/matches", label: "Jobs", icon: BriefcaseBusiness },
  { href: "/board", label: "Board", icon: KanbanSquare },
  { href: "/applied", label: "Applied jobs", icon: ClipboardCheck },
  { href: "/table", label: "All applications", icon: Rows3 },
  { href: "/questions", label: "Question bank", icon: MessagesSquare },
  { href: "/insights", label: "Insights", icon: ChartNoAxesColumn },
  { href: "/assistant", label: "Assistant", icon: Bot },
  { href: "/settings", label: "Settings", icon: Settings },
];

/** The phone's bottom bar. Everything else is under More. */
export const BAR = ["/home", "/matches", "/board"];

export const isHere = (path: string, href: string) => path === href || path.startsWith(`${href}/`);

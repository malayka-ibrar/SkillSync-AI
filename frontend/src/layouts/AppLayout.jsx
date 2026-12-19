import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { LayoutDashboard, Search, Sparkles, Bookmark, ClipboardList, MessageSquareHeart, UserCog, LogOut, Menu, X, Workflow } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const nav = [
  ["/app/dashboard", "Dashboard", LayoutDashboard], ["/app/recommendations", "Recommendations", Sparkles], ["/app/jobs", "Job discovery", Search],
  ["/app/saved", "Saved jobs", Bookmark], ["/app/applications", "Applications", ClipboardList], ["/app/feedback", "Feedback", MessageSquareHeart], ["/app/settings", "Profile & settings", UserCog],
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const nav2 = useNavigate();
  const [open, setOpen] = useState(false);
  const out = async () => { await logout(); nav2("/"); };
  const links = (
    <nav className="flex flex-col gap-1 px-3">
      {nav.map(([to, label, Icon]) => (
        <NavLink key={to} to={to} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold ${isActive ? "bg-brand-600 text-white" : "text-blue-100 hover:bg-navy-800"}`}>
          <Icon className="h-4 w-4" />{label}
        </NavLink>
      ))}
    </nav>
  );
  return (
    <div className="flex min-h-full">
      <aside className="hidden w-64 shrink-0 flex-col bg-navy-900 py-5 md:flex">
        <div className="mb-6 flex items-center gap-2 px-6 text-lg font-extrabold text-white"><Workflow className="h-5 w-5 text-brand-500" />SkillSync AI</div>
        {links}
        <div className="mt-auto border-t border-navy-800 px-6 pt-4 text-sm text-blue-100">
          <p className="truncate font-semibold text-white">{user?.full_name}</p><p className="truncate text-xs">{user?.email}</p>
          <button onClick={out} className="mt-3 inline-flex items-center gap-2 text-xs font-semibold hover:text-white"><LogOut className="h-4 w-4" />Log out</button>
        </div>
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 md:hidden"><div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-64 bg-navy-900 py-5"><button aria-label="Close menu" onClick={() => setOpen(false)} className="absolute right-3 top-3 text-white"><X /></button>
            <div className="mb-6 px-6 text-lg font-extrabold text-white">SkillSync AI</div>{links}
            <button onClick={out} className="mt-6 px-6 text-sm font-semibold text-blue-100">Log out</button></aside></div>
      )}
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <button aria-label="Open menu" onClick={() => setOpen(true)}><Menu /></button><span className="font-extrabold text-navy-900">SkillSync AI</span><span className="w-6" />
        </header>
        <main className="mx-auto max-w-6xl p-4 sm:p-8"><Outlet /></main>
      </div>
    </div>
  );
}

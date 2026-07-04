"use client";
import { NavLink } from "./ui";

export function Nav() {
  return (
    <nav className="w-56 border-r border-border p-4 hidden md:block">
      <div className="font-semibold mb-4">Career Agent</div>
      <div className="space-y-1">
        <NavLink href="/">Dashboard</NavLink>
        <NavLink href="/jobs">Jobs</NavLink>
        <NavLink href="/applications">Applications</NavLink>
        <NavLink href="/resume">Resume</NavLink>
        <NavLink href="/settings">Settings</NavLink>
      </div>
    </nav>
  );
}

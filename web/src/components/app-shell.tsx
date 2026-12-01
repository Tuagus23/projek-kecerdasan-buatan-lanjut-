"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  FlaskConical,
  ImageIcon,
  ScanLine,
  Video,
  GitBranch,
  RefreshCw,
  Cable,
  Database,
  ChevronRight,
} from "lucide-react";
import {
  Highlight,
  HighlightItem,
} from "@animate-ui/react/primitives/effects/highlight";
import { Button } from "@animate-ui/react/primitives/buttons/button";
import { useResearch } from "./providers";
import { REPOSITORY_URL } from "@/lib/site";
const links = [
  { href: "/", label: "Analisis foto", short: "Foto", icon: ImageIcon },
  { href: "/video", label: "Pelacakan video", short: "Video", icon: Video },
  {
    href: "/eksperimen",
    label: "Model & eksperimen",
    short: "Eksperimen",
    icon: FlaskConical,
  },
  {
    href: "/panduan",
    label: "Panduan riset",
    short: "Panduan",
    icon: BookOpen,
  },
];
export function AppSidebar() {
  const pathname = usePathname();
  const { state, health, databaseState, refresh } = useResearch();
  return (
    <aside className="app-sidebar" aria-label="Navigasi utama">
      <Link className="brand" href="/" aria-label="Lajur, beranda">
        <span className="brand-symbol">
          <ScanLine aria-hidden="true" />
        </span>
        <span>
          Lajur<small>Vehicle research workspace</small>
        </span>
      </Link>
      <nav aria-label="Ruang kerja">
        <Highlight
          mode="parent"
          controlledItems
          value={pathname}
          hover={false}
          click={false}
          className="nav-highlight"
          containerClassName="nav-links"
        >
          {links.map(({ href, label, short, icon: Icon }) => (
            <HighlightItem key={href} value={href} asChild>
              <Link
                href={href}
                className="nav-link"
                aria-current={pathname === href ? "page" : undefined}
                aria-label={label}
              >
                <Icon aria-hidden="true" />
                <span className="nav-label">{label}</span>
                <span className="nav-short" aria-hidden="true">
                  {short}
                </span>
              </Link>
            </HighlightItem>
          ))}
        </Highlight>
      </nav>
      <div className="sidebar-bottom">
        <div className="connection-card">
          <div className="connection-heading">
            <Cable aria-hidden="true" />
            <span>Server riset</span>
            <span className="status-dot" data-state={state} />
          </div>
          <p>
            <span className="mobile-server-label">Riset · </span>
            {state === "online"
              ? `Terhubung · ${health?.device.toUpperCase()}`
              : state === "checking"
                ? "Memeriksa koneksi…"
                : "Belum terhubung"}
          </p>
          <small>
            Video dan EasyOCR memerlukan server Python. OCR foto tersedia di
            browser.
          </small>
          <Button
            className="connection-retry"
            onClick={() => void refresh()}
            disabled={state === "checking"}
          >
            <RefreshCw aria-hidden="true" />
            Periksa koneksi
          </Button>
        </div>
        <div className="database-mini">
          <Database aria-hidden="true" />
          <span>
            Neon ·{" "}
            {databaseState === "online"
              ? "Terhubung"
              : databaseState === "checking"
                ? "Memeriksa…"
                : "Belum terhubung"}
          </span>
          <span className="status-dot" data-state={databaseState} />
        </div>
        <a
          href={REPOSITORY_URL}
          className="repository-link"
          target="_blank"
          rel="noopener noreferrer"
        >
          <GitBranch aria-hidden="true" />
          Sumber di GitHub
        </a>
        <span className="project-note">Riset TNKB Bali · DK</span>
      </div>
    </aside>
  );
}
export function WorkspaceTopbar() {
  const pathname = usePathname();
  const current = links.find((link) => link.href === pathname);
  const { state } = useResearch();
  return (
    <header className="workspace-topbar">
      <div className="breadcrumbs">
        <span>Ruang kerja</span>
        <ChevronRight aria-hidden="true" />
        <span>{current?.label ?? "Lajur"}</span>
      </div>
      <span className="runtime-indicator">
        <span className="status-dot" data-state={state} />
        {state === "online"
          ? "Server riset terhubung"
          : state === "checking"
            ? "Memeriksa koneksi"
            : "Mode browser tersedia"}
      </span>
    </header>
  );
}

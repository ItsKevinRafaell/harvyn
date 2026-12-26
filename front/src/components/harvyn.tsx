"use client";

import Link from "next/link";
import { cn } from "@/lib/utils";

/* Token warning Figma: #fef9c3 / text #854d0e — globals.css masih #fef3c7/#92400e.
   Di-slice lokal dulu biar persis; token dipindah belakangan. */
export const WARNING_BG = "#fef9c3";
export const WARNING_TEXT = "#854d0e";

export function Pill({
  label,
  tone,
  className,
}: {
  label: string;
  tone: "success" | "warning" | "danger";
  className?: string;
}) {
  const toneCls =
    tone === "danger"
      ? "bg-[#fee2e2] text-[#991b1b]"
      : tone === "warning"
        ? "text-[#854d0e]"
        : "bg-[#e7f3e2] text-[#164121]";
  return (
    <span
      className={cn(
        "inline-flex h-6 items-center justify-center gap-1 rounded-full px-3 text-[13px] font-semibold leading-[18px]",
        tone === "warning" ? "" : toneCls,
        className
      )}
      style={tone === "warning" ? { backgroundColor: WARNING_BG, color: WARNING_TEXT } : undefined}
    >
      {label}
    </span>
  );
}

/* Gradient asisten (dipakai kartu Rencana Kirim, avatar AI, badge, tombol Tinjau). */
export const AI_GRADIENT =
  "linear-gradient(180deg, rgb(60,130,15) 0%, rgb(50,116,11) 17%, rgb(40,103,9) 48%, rgb(54,125,12) 80%, rgb(60,130,15) 100%)";

export const CARD_SHADOW = "0px 1px 1.5px #1118270a, 0px 4px 7px #1118271a";

export function Card({
  children,
  className,
  style,
  onClick,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
  onClick?: React.MouseEventHandler<HTMLDivElement>;
}) {
  return (
    <div
      onClick={onClick}
      className={cn("rounded-[20px] border border-[#d5e2d3] bg-white", className)}
      style={{ boxShadow: CARD_SHADOW, ...style }}
    >
      {children}
    </div>
  );
}

export function Btn({
  children,
  variant = "primary",
  onClick,
  disabled,
  className,
  type = "button",
}: {
  children: React.ReactNode;
  variant?: "primary" | "outline" | "disabled";
  onClick?: () => void;
  disabled?: boolean;
  className?: string;
  type?: "button" | "submit";
}) {
  const base =
    "inline-flex h-11 items-center justify-center gap-2 rounded-xl px-4 text-[16px] font-semibold leading-[22px] transition-colors";
  const styles =
    variant === "primary"
      ? "bg-[#367d0c] text-white hover:bg-[#2f720b]"
      : variant === "outline"
        ? "border border-[#367d0c] bg-white text-[#111827] hover:bg-[#e7f3e2]"
        : "bg-[#d1d5db] text-[#4b5563]";
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cn(base, styles, disabled && "cursor-not-allowed", className)}
    >
      {children}
    </button>
  );
}

/* Header halaman: judul 34px + subjudul + divider. */
export function PageHeader({
  title,
  subtitle,
  right,
}: {
  title: string;
  subtitle: string;
  right?: React.ReactNode;
}) {
  return (
    <div className="flex w-full flex-col gap-4">
      <div className="flex h-[70px] items-center gap-4">
        <div className="flex flex-1 flex-col gap-2">
          <h1 className="text-[34px] font-bold leading-[42px] tracking-[-0.5px] text-[#111827]">
            {title}
          </h1>
          <p className="text-[16px] leading-[22px] text-[#4b5563]">{subtitle}</p>
        </div>
        {right}
      </div>
      <div className="h-px w-full bg-[#e2ece0]" />
    </div>
  );
}

export function ArrowLink({ href }: { href: string }) {
  return (
    <Link
      href={href}
      className="text-[#4b5563] hover:text-[#164121]"
      aria-label="buka"
    >
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M5 12h14M12 5l7 7-7 7" />
      </svg>
    </Link>
  );
}

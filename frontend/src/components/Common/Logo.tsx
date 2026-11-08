import { Link } from "@tanstack/react-router"

import { cn } from "@/lib/utils"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  asLink = true,
}: LogoProps) {
  const full = (
    <span
      className={cn(
        "font-semibold text-lg tracking-tight",
        variant === "responsive" && "group-data-[collapsible=icon]:hidden",
        className,
      )}
    >
      SearchJob
    </span>
  )
  const icon = (
    <span
      className={cn(
        "font-bold text-lg",
        variant === "responsive" &&
          "hidden group-data-[collapsible=icon]:block",
        className,
      )}
    >
      SJ
    </span>
  )
  const content =
    variant === "responsive" ? (
      <>
        {full}
        {icon}
      </>
    ) : variant === "full" ? (
      full
    ) : (
      icon
    )

  if (!asLink) {
    return content
  }

  return <Link to="/">{content}</Link>
}

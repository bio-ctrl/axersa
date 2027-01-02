import * as React from "react";
import { PanelLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type SidebarContextValue = {
  open: boolean;
  setOpen: React.Dispatch<React.SetStateAction<boolean>>;
  toggleSidebar: () => void;
};
const SidebarContext = React.createContext<SidebarContextValue | null>(null);

function useSidebar() {
  const context = React.useContext(SidebarContext);
  if (!context) throw new Error("Sidebar components must be used inside SidebarProvider.");
  return context;
}

export function SidebarProvider({
  children,
  defaultOpen = true,
  className
}: React.HTMLAttributes<HTMLDivElement> & { defaultOpen?: boolean }) {
  const [open, setOpen] = React.useState(defaultOpen);
  const toggleSidebar = React.useCallback(() => setOpen((value) => !value), []);
  const value = React.useMemo(() => ({ open, setOpen, toggleSidebar }), [open, toggleSidebar]);
  return (
    <SidebarContext.Provider value={value}>
      <div data-slot="sidebar-wrapper" className={cn("group/sidebar-wrapper flex min-h-svh w-full", className)}>
        {children}
      </div>
    </SidebarContext.Provider>
  );
}

export function Sidebar({ children, className }: React.HTMLAttributes<HTMLElement>) {
  const { open } = useSidebar();
  return (
    <aside
      data-slot="sidebar"
      data-collapsed={!open}
      className={cn("group/sidebar relative z-20 hidden shrink-0 text-foreground transition-[width] duration-200 ease-linear md:flex", open ? "w-60" : "w-[4.25rem]", className)}
    >
      <div className="flex h-svh w-full flex-col border-r bg-card">{children}</div>
    </aside>
  );
}

export function SidebarHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-header" className={cn("flex min-h-[72px] items-center gap-3 border-b px-4", className)} {...props} />;
}
export function SidebarContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-content" className={cn("min-h-0 flex-1 overflow-auto px-3 py-5", className)} {...props} />;
}
export function SidebarGroup({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-group" className={cn("flex w-full min-w-0 flex-col gap-2", className)} {...props} />;
}
export function SidebarGroupLabel({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-group-label" className={cn("px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground group-data-[collapsed=true]/sidebar:sr-only", className)} {...props} />;
}
export function SidebarMenu({ className, ...props }: React.HTMLAttributes<HTMLUListElement>) {
  return <ul data-slot="sidebar-menu" className={cn("flex w-full min-w-0 flex-col gap-1", className)} {...props} />;
}
export function SidebarMenuItem({ className, ...props }: React.LiHTMLAttributes<HTMLLIElement>) {
  return <li data-slot="sidebar-menu-item" className={cn("group/menu-item relative min-w-0", className)} {...props} />;
}
export function SidebarMenuButton({
  isActive = false,
  tooltip,
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { isActive?: boolean; tooltip?: string }) {
  return (
    <button
      data-slot="sidebar-menu-button"
      data-active={isActive}
      title={tooltip}
      className={cn(
        "peer/menu-button flex h-10 w-full min-w-0 items-center gap-3 overflow-hidden rounded-md px-3 text-left text-sm font-medium text-muted-foreground outline-none transition-colors hover:bg-muted hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 data-[active=true]:bg-accent data-[active=true]:text-accent-foreground group-data-[collapsed=true]/sidebar:justify-center group-data-[collapsed=true]/sidebar:px-0",
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}
export function SidebarFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-footer" className={cn("mt-auto border-t p-3", className)} {...props} />;
}
export function SidebarInset({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div data-slot="sidebar-inset" className={cn("relative min-h-svh min-w-0 flex-1 bg-background", className)} {...props} />;
}
export function SidebarTrigger({ className, onClick, ...props }: React.ComponentProps<typeof Button>) {
  const { toggleSidebar } = useSidebar();
  return (
    <Button
      data-slot="sidebar-trigger"
      type="button"
      size="icon"
      variant="ghost"
      aria-label="Toggle sidebar"
      title="Toggle sidebar"
      className={cn("size-8 shrink-0", className)}
      onClick={(event) => { onClick?.(event); toggleSidebar(); }}
      {...props}
    >
      <PanelLeft className="size-4" />
    </Button>
  );
}

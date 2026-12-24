import type { Metadata } from "next";
import SiteNav from "@/components/SiteNav";

export const metadata: Metadata = {
  title: "Install the extension",
  description: "Download the Blearn extension and install it in Blender 5.2 LTS or newer.",
};

const VERSION = "0.1.0";

const Menu = ({ children }: { children: React.ReactNode }) => <strong className="font-semibold text-fg">{children}</strong>;

const STEPS: { title: string; body: React.ReactNode }[] = [
  { title: "Download the zip", body: "Use the button above, and don't unpack the file. If your browser unpacks it for you, download it again with that setting off." },
  {
    title: "Open the extension settings",
    body: (
      <>
        In Blender, open <Menu>Edit &gt; Preferences</Menu> and choose <Menu>Get Extensions</Menu> on the left.
      </>
    ),
  },
  {
    title: "Install the file",
    body: (
      <>
        Click the small down arrow at the top right, choose <Menu>Install from Disk</Menu> and pick the zip you downloaded.
      </>
    ),
  },
  {
    title: "Open the Blearn tab",
    body: (
      <>
        Close Preferences, move the mouse over the 3D viewport and press <kbd className="key-chip inline-block bg-white/10 text-fg">N</kbd>. Click the <Menu>Blearn</Menu> tab at the edge of the sidebar.
      </>
    ),
  },
];

export default function ExtensionPage() {
  return (
    <>
      <SiteNav active="/extension" />
      <main className="flex-1 w-full mx-auto max-w-2xl px-5 pt-8 md:pt-16 pb-28 md:pb-16">
        <h1 className="font-[family-name:var(--font-display)] text-4xl md:text-5xl font-bold tracking-tight">Install the extension</h1>
        <p className="mt-4 text-muted leading-relaxed">
          The extension adds a Blearn tab to Blender. It loads the starter file for a lesson, checks your work without the internet and tells you what to fix.
        </p>
        <p className="mt-6 rounded-2xl border border-accent/50 bg-accent/10 p-4 leading-relaxed">
          <strong className="font-semibold">Open this page on the PC where you use Blender.</strong> The download has to land on that PC, not on your phone.
        </p>
        <a href={`/downloads/blearn-${VERSION}.zip`} download className="btn btn-primary mt-8 px-6 py-3.5 text-base">
          Download for Blender
        </a>
        <p className="mt-3 text-sm text-muted">Version {VERSION}. Needs Blender 5.2 LTS or newer.</p>

        <h2 className="mt-12 text-xl font-bold">Install it</h2>
        <ol className="mt-5 grid gap-6">
          {STEPS.map((step, i) => (
            <li key={step.title} className="flex gap-4">
              <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent font-bold text-black" aria-hidden>
                {i + 1}
              </span>
              <div>
                <h3 className="pt-1 font-semibold">{step.title}</h3>
                <p className="mt-1 text-muted leading-relaxed">{step.body}</p>
              </div>
            </li>
          ))}
        </ol>

        <h2 className="mt-12 text-xl font-bold">Use it</h2>
        <p className="mt-3 text-muted leading-relaxed">
          In a new Blender file, first click the grey cube in the middle and press <Menu>Delete</Menu>, because it can hide the starter object. Pick a lesson in the Blearn tab and press <Menu>Load starter file</Menu>. When you finish the exercise, press <Menu>Check my work</Menu>, then <Menu>Send to site</Menu> to tick the lesson off here.
        </p>
        <p className="mt-3 text-muted leading-relaxed">
          If Send to site opens the wrong address, open <Menu>Edit &gt; Preferences &gt; Add-ons</Menu>, expand Blearn and type the address of this site into <Menu>Site address</Menu>. Leave it empty to use the address built into the extension.
        </p>
      </main>
    </>
  );
}

import type { Metadata } from "next";
import Image, { type StaticImageData } from "next/image";
import SiteNav from "@/components/SiteNav";
import install from "./install.webp";
import panel from "./panel.webp";

export const metadata: Metadata = {
  title: "Install the extension",
  description: "Download the Blearn extension and install it in Blender 5.2 LTS or newer.",
};

const VERSION = "0.1.0";

const Menu = ({ children }: { children: React.ReactNode }) => <strong className="font-semibold text-fg">{children}</strong>;

/** A picture taken in Blender 5.2, at most at its own size so the text in it stays sharp. */
const Shot = ({ src, alt }: { src: StaticImageData; alt: string }) => <Image src={src} alt={alt} unoptimized className="mt-4 h-auto max-w-full rounded-md border-2 border-gap" />;

const STEPS: { title: string; body: React.ReactNode; picture?: { src: StaticImageData; alt: string } }[] = [
  { title: "Download the zip", body: "Use the button above, and don't unpack the file. If your browser unpacks it for you, download it again with that setting off." },
  {
    title: "Open the extension settings",
    body: (
      <>
        In Blender, open <Menu>Edit &gt; Preferences</Menu> and choose <Menu>Get Extensions</Menu> on the left. You don&apos;t need to answer the question about Internet access.
      </>
    ),
  },
  {
    title: "Install the file",
    picture: { src: install, alt: "The top right of the Preferences window. The button with only an arrow is clicked, and its menu ends with Install from Disk." },
    body: (
      <>
        At the top right, beside the box <Menu>Repositories</Menu>, is a small button that shows only an arrow. Click it and choose <Menu>Install from Disk</Menu>. Click <Menu>Downloads</Menu> on the left, then the zip, then the button <Menu>Install from Disk</Menu> at the bottom right.
      </>
    ),
  },
  {
    title: "Open the Blearn tab",
    body: (
      <>
        Close Preferences, move the mouse over the 3D viewport and press <kbd className="key-chip">N</kbd>. Click the <Menu>Blearn</Menu> tab at the edge of the sidebar.
      </>
    ),
  },
];

export default function ExtensionPage() {
  return (
    <>
      <SiteNav active="/extension" />
      <main id="content" className="area pt-8 md:pt-16 pb-28 md:pb-16">
        <h1 className="font-display text-4xl md:text-5xl font-semibold">Install the extension</h1>
        <p className="mt-4 text-muted leading-relaxed">
          The extension adds a Blearn tab to Blender. It loads the starter file for a lesson, checks your work without the internet and tells you what to fix.
        </p>
        <p className="mt-6 rounded-md bg-card p-4 leading-relaxed">
          <strong className="font-semibold">Open this page on the PC where you use Blender.</strong> The download has to land on that PC, not on your phone.
        </p>
        <a href={`/downloads/blearn-${VERSION}.zip`} download className="btn btn-primary mt-8 px-6 py-3.5 text-base">
          Download for Blender
        </a>
        <p className="mt-3 text-sm text-muted">Version {VERSION}. Needs Blender 5.2 LTS or newer. Free software under the{" "}
          <a href="https://www.gnu.org/licenses/gpl-3.0.html" className="text-accent-text underline underline-offset-4">
            GPL, version 3 or later
          </a>
          .</p>

        <h2 className="mt-12 font-display text-2xl font-semibold">Install it</h2>
        <ol className="mt-5 grid gap-6">
          {STEPS.map((step, i) => (
            <li key={step.title} className="flex gap-4">
              <span className="grid size-8 shrink-0 place-items-center rounded-full bg-field font-bold" aria-hidden>
                {i + 1}
              </span>
              <div>
                <h3 className="pt-1 font-semibold">{step.title}</h3>
                <p className="mt-1 text-muted leading-relaxed">{step.body}</p>
                {step.picture && <Shot {...step.picture} />}
              </div>
            </li>
          ))}
        </ol>

        <h2 className="mt-12 font-display text-2xl font-semibold">Use it</h2>
        <p className="mt-3 text-muted leading-relaxed">
          In a new Blender file, first click the gray cube in the middle and press <Menu>Delete</Menu>, because it can hide the starter object. Pick a level and a lesson at the top of the Blearn tab, and press <Menu>Load starter file</Menu>. When you finish the exercise, press <Menu>Check my work</Menu>. <Menu>Show me</Menu> beside a mistake selects it in your scene. When every check passes, press <Menu>Send to site</Menu> to tick the lesson off here.
        </p>
        <Shot src={panel} alt="A bench with one short leg in Blender. The Blearn tab beside it says 5 of 6 checks pass, that the bench rests on 3 places and needs 4, and how to repair it, with the button Show me." />
        <p className="mt-3 text-muted leading-relaxed">
          If Send to site opens the wrong address, open <Menu>Edit &gt; Preferences &gt; Add-ons</Menu>, expand Blearn and type the address of this site into <Menu>Site address</Menu>. Leave it empty to use the address built into the extension.
        </p>
      </main>
    </>
  );
}

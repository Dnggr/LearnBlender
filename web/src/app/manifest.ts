import type { MetadataRoute } from "next";
import { COLORS } from "@/lib/ui/colors";

/** Lets phones "Add to Home Screen" and open Blearn like an app. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Blearn: learn Blender by building",
    short_name: "Blearn",
    description: "Short Blender lessons with a 3D model you can click, and an extension that checks your work.",
    start_url: "/",
    display: "standalone",
    orientation: "portrait",
    background_color: COLORS.gap,
    theme_color: COLORS.head,
    icons: [
      { src: "/icon", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/apple-icon", sizes: "180x180", type: "image/png", purpose: "any" },
    ],
    shortcuts: [
      { name: "Lessons", url: "/learn" },
      { name: "Review", url: "/review" },
      { name: "Extension", url: "/extension" },
    ],
  };
}

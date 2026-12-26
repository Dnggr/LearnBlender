import { Icon } from "../ui";

/** Saves a file that the learner opens in Blender or Unity. */
export default function DownloadButton({ url, file }: { url: string; file: string }) {
  return (
    <a href={url} download={file} className="btn btn-ghost min-h-11 px-5">
      <Icon.Download width={18} height={18} aria-hidden />
      Download {file}
    </a>
  );
}

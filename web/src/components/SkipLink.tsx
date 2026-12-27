"use client";

/**
 * Seen only with the keyboard: the first Tab of a page jumps over the links. It moves the focus by itself and leaves the
 * address alone, because on the page of a result the part after `#` is the result. And a page from before is still in the
 * document, hidden, with a `main` of its own.
 */
export default function SkipLink() {
  return (
    <a
      href="#content"
      onClick={(e) => {
        const main = [...document.querySelectorAll("main")].find((one) => one.getClientRects().length > 0);
        if (!main) return;
        e.preventDefault();
        main.tabIndex = -1;
        main.addEventListener("blur", () => main.removeAttribute("tabindex"), { once: true });
        main.focus();
      }}
      className="btn btn-primary sr-only focus:not-sr-only focus:fixed focus:top-1 focus:left-1 focus:z-50 focus:px-4 focus:py-2"
    >
      Skip to content
    </a>
  );
}

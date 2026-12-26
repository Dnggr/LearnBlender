/** The same text with a hyphen that no line ends at in each lesson number, so that "1-02" is never cut in two. */
export const wholeIds = (text: string) => text.replace(/\b(\d)-(\d\d)\b/g, "$1\u2011$2");

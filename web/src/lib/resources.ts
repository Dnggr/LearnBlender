/**
 * The list on the Free resources page. Only add something after reading, on its own site, the words that make it
 * free. `terms` says no more than what was read there.
 */
export const RESOURCE_GROUPS = [
  { id: "blender", name: "Blender and its manual" },
  { id: "assets", name: "Models, textures and lighting" },
  { id: "help", name: "Help when you are stuck" },
  { id: "more", name: "Reference and other tools" },
] as const;

export interface Resource {
  group: (typeof RESOURCE_GROUPS)[number]["id"];
  name: string;
  url: string;
  /** what it is good for at this stage, in a sentence or two */
  about: string;
  /** what "free" means there */
  terms: string;
}

export const RESOURCES: Resource[] = [
  {
    group: "blender",
    name: "Download Blender",
    url: "https://www.blender.org/download/",
    about: "The official download. This course uses Blender 5.2 LTS.",
    terms: "Free and open source (GNU GPL). Use it for anything, also paid work.",
  },
  {
    group: "blender",
    name: "Blender 5.2 manual",
    url: "https://docs.blender.org/manual/en/5.2/",
    about: "Explains every tool and setting. Search it when you want to know what a button does.",
    terms: "Free to read. The text is CC BY-SA.",
  },
  {
    group: "blender",
    name: "Default keys",
    url: "https://docs.blender.org/manual/en/latest/interface/keymap/blender_default.html",
    about: "The most used keys on one page. It is from the manual of the newest Blender, so a key can differ from 5.2.",
    terms: "Free to read. The text is CC BY-SA.",
  },
  {
    group: "blender",
    name: "Blender Fundamentals",
    url: "https://studio.blender.org/training/blender-fundamentals-45-lts/",
    about: "Short lessons with video from the makers of Blender, for new users. Most were made for Blender 4.5, so some buttons may look different.",
    terms: "Lessons marked Free are free to watch. The site also sells a subscription, which this course does not need.",
  },
  {
    group: "blender",
    name: "Blender Extensions",
    url: "https://extensions.blender.org/",
    about: "The official place for add-ons and themes. You don't need any for the first lessons.",
    terms: "Free and open source.",
  },
  {
    group: "assets",
    name: "Poly Haven",
    url: "https://polyhaven.com/",
    about: "Realistic textures, models and HDRIs, which are pictures that light a whole scene.",
    terms: "CC0: use anywhere, no credit needed. No account.",
  },
  {
    group: "assets",
    name: "ambientCG",
    url: "https://ambientcg.com/",
    about: "Surfaces such as wood, metal, fabric and tiles, for when you start with materials.",
    terms: "CC0: use anywhere, no credit needed.",
  },
  {
    group: "assets",
    name: "Kenney",
    url: "https://kenney.nl/assets",
    about: "Packs of simple game models, such as furniture and nature. Good for filling a scene, and for seeing how little detail a model needs.",
    terms: "CC0: use anywhere, no credit needed.",
  },
  {
    group: "assets",
    name: "The Base Mesh",
    url: "https://www.thebasemesh.com/model-library",
    about: "Over a thousand plain models of everyday things, at their real size. Use one as a start, or to compare with your own.",
    terms: "CC0: use anywhere, no credit needed. The site asks you not to sell its models unchanged.",
  },
  {
    group: "assets",
    name: "Blender demo files",
    url: "https://www.blender.org/download/demo-files/",
    about: "Finished scenes to open and take apart, and human base meshes for sculpting. Some files are very large.",
    terms: "Free download. The licence is next to each file: CC0, CC BY or CC BY-SA.",
  },
  {
    group: "help",
    name: "Blender Artists",
    url: "https://blenderartists.org/",
    about: "A large forum for Blender users. Search it first, then ask under Technical Support with a screenshot of your problem.",
    terms: "Free to use. You need an account to post.",
  },
  {
    group: "help",
    name: "Recovering data",
    url: "https://docs.blender.org/manual/en/5.2/troubleshooting/recover.html",
    about: "How to get your work back after a crash, or when you closed Blender without saving. From the 5.2 manual.",
    terms: "Free to read. The text is CC BY-SA.",
  },
  {
    group: "more",
    name: "Glossary",
    url: "https://docs.blender.org/manual/en/latest/glossary/",
    about: "Short meanings of Blender words such as armature, bevel and mesh. From the manual of the newest Blender.",
    terms: "Free to read. The text is CC BY-SA.",
  },
  {
    group: "more",
    name: "Wikimedia Commons",
    url: "https://commons.wikimedia.org/wiki/Main_Page",
    about: "Photos of almost anything. Look at a few of the real object before you model it.",
    terms: "Free to use. Each file has its own licence on its page, and many ask for credit.",
  },
  {
    group: "more",
    name: "Krita",
    url: "https://krita.org/en/download/",
    about: "A painting program. Use it to draw your own textures.",
    terms: "Free and open source (GNU GPL) from this page. The versions in app stores can cost money.",
  },
  {
    group: "more",
    name: "GIMP",
    url: "https://www.gimp.org/downloads/",
    about: "An image editor. Use it to crop a photo or change its colours before it becomes a texture.",
    terms: "Free and open source (GNU GPL).",
  },
];

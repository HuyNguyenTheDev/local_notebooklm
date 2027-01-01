const TONES = {
  indigo: "bg-primary-container text-on-primary-container",
  blue: "bg-[#d3e4fe] text-[#1d4ed8] dark:bg-[#253c5e] dark:text-[#a9cbfb]",
  teal: "bg-[#cdf3ea] text-[#0f766e] dark:bg-[#1f4743] dark:text-[#8fe0d0]",
  purple: "bg-[#f3e0fd] text-[#86198f] dark:bg-[#47305a] dark:text-[#e3b8f7]",
  amber: "bg-[#fdeac4] text-[#92400e] dark:bg-[#4c3a20] dark:text-[#f5cf8b]",
  rose: "bg-[#ffdfe3] text-[#be123c] dark:bg-[#52303c] dark:text-[#fbb6c3]",
};

type Tone = keyof typeof TONES;

/** Words in a name, without Vietnamese accents, and their icon. The first match wins. */
const TOPICS: [words: string, icon: string, tone: Tone][] = [
  ["luat|hien phap|phap ly|law|legal", "gavel", "indigo"],
  ["thong ke|xac suat|toan|du lieu|statistics?|maths?|data", "analytics", "blue"],
  ["tieng \\w+|ngoai ngu|tu vung|english|ielts|toeic|languages?|vocabulary", "translate", "teal"],
  ["ai|tri tue nhan tao|hoc may|hoc sau|machine learning|deep learning|llm", "neurology", "purple"],
  ["lap trinh|phan mem|code|coding|programming|python|java|javascript|sql|software", "code", "blue"],
  ["lich su|history", "history_edu", "amber"],
  ["kinh te|tai chinh|ke toan|kinh doanh|marketing|economics?|finance|business", "trending_up", "rose"],
  ["vat ly|hoa hoc|sinh hoc|physics|chemistry|biology|science", "science", "teal"],
  ["triet hoc|tam ly|philosophy|psychology", "psychology", "purple"],
];

const MATCHERS = TOPICS.map(([words, icon, tone]) => ({ pattern: new RegExp(`\\b(${words})\\b`), icon, tone }));
const TONE_NAMES = Object.keys(TONES) as Tone[];

function pickIcon(name: string): { icon: string; tone: Tone } {
  const plain = name.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/đ/g, "d");
  const match = MATCHERS.find(({ pattern }) => pattern.test(plain));
  if (match) return match;
  // No known topic: a book, in a color that stays the same for the same name.
  const sum = Array.from(plain).reduce((total, letter) => total + letter.charCodeAt(0), 0);
  return { icon: "menu_book", tone: TONE_NAMES[sum % TONE_NAMES.length] };
}

/** Shows what a workspace is about, guessed from its name. */
export default function WorkspaceIcon({ name }: { name: string }) {
  const { icon, tone } = pickIcon(name);
  return (
    <span
      aria-hidden="true"
      className={`material-symbols-outlined flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-2xl text-[24px] ${TONES[tone]}`}
    >
      {icon}
    </span>
  );
}

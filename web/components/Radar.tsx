import type { RadarTopic } from "@/types/digest";

const REPO = process.env.NEXT_PUBLIC_REPO_SLUG || "dev2180/daily-research-paper";

/* Same mechanism as CadenceControl: a static page cannot save anything, so the
   button opens a prefilled issue and the set_topic workflow does the rest. */
const ADD_TOPIC_URL =
  `https://github.com/${REPO}/issues/new` +
  `?title=${encodeURIComponent("topic: ")}` +
  `&body=${encodeURIComponent(
    [
      "Finish the title, then submit. Examples:",
      "",
      "- `topic: game engines`",
      "- `topic: game engines | godot, unreal engine, bevy`",
      "- `topic: remove game engines`",
    ].join("\n"),
  )}`;

export default function Radar({ topics }: { topics: RadarTopic[] }) {
  if (!topics.length) return null;

  return (
    <section aria-labelledby="radar-heading" className="border-b border-rule py-10 sm:py-14">
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-4">
        <h2
          id="radar-heading"
          className="wd-tight text-[clamp(1.6rem,3.4vw,2.25rem)] font-extrabold uppercase leading-none tracking-[-0.02em]"
        >
          Your radar
        </h2>
        <a
          href={ADD_TOPIC_URL}
          target="_blank"
          rel="noreferrer"
          className="cadence-option shrink-0 border-2 px-4 py-2 text-[14px] font-bold no-underline"
        >
          Add a topic &rarr;
        </a>
      </div>

      <div className="grid gap-x-10 gap-y-9 sm:grid-cols-2 lg:grid-cols-3">
        {topics.map((t) => (
          <div key={t.topic} className="min-w-0 border-t-2 border-ink pt-4">
            <h3 className="text-[1.05rem] font-extrabold leading-tight">{t.topic}</h3>
            {t.items.length ? (
              <ul className="mt-2">
                {t.items.map((x) => (
                  <li key={x.id} className="border-b border-rule py-4 last:border-b-0">
                    <a
                      href={x.url}
                      target="_blank"
                      rel="noreferrer"
                      className="ulink text-[15px] font-semibold leading-snug [overflow-wrap:anywhere]"
                    >
                      {x.title}
                    </a>
                    <p className="pretty mt-1.5 text-[13.5px] leading-snug text-ink-2">{x.why}</p>
                    <p className="tnum mt-1.5 text-[12.5px] font-medium text-ink-3">
                      {x.kind} · {x.note}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-[13.5px] text-ink-3">Nothing new worth your time today.</p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

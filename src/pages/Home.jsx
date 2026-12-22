import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { supabase } from "../lib/supabaseClient";

const MARKET_AREAS = [
  { icon: "🏠", title: "Home & Organization", description: "Storage, everyday upgrades, kitchen essentials, and practical home finds." },
  { icon: "🐾", title: "Pets", description: "Useful products for dogs, cats, and the people who care for them." },
  { icon: "🎁", title: "Gifts & Occasions", description: "Gift ideas across interests, budgets, and the moments worth celebrating." },
  { icon: "🧰", title: "Tools & Work", description: "Tools, workwear, and equipment that solve everyday problems." },
  { icon: "📱", title: "Technology", description: "Everyday tech, accessories, and useful devices." },
  { icon: "🍳", title: "Kitchen & Food", description: "Meal preparation, kitchen tools, and practical food-storage ideas." },
  { icon: "🚶", title: "Lifestyle & Outdoors", description: "Travel, fitness, outdoor activities, and everyday convenience." },
  { icon: "✨", title: "Personal Care", description: "Beauty, grooming, and personal-care products across a range of needs." },
];

export default function Home() {
  const [boards, setBoards] = useState([]);

  useEffect(() => {
    let active = true;
    const loadBoards = async () => {
      const { data } = await supabase.from("agent_board_settings")
        .select("board_name,slug,description")
        .eq("is_active", true)
        .order("board_name", { ascending: true })
        .limit(8);
      if (active) setBoards(data || []);
    };
    loadBoards();
    let refreshTimer;
    const scheduleRefresh = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(loadBoards, 350);
    };
    const channel = supabase.channel("jrc-finds-home-boards")
      .on("postgres_changes", {
        event: "*", schema: "public", table: "agent_board_settings",
      }, scheduleRefresh)
      .subscribe();
    return () => {
      active = false;
      window.clearTimeout(refreshTimer);
      supabase.removeChannel(channel);
    };
  }, []);

  return (
    <>
      <section className="bg-stone-900 px-6 py-24 text-white">
        <div className="mx-auto max-w-6xl">
          <p className="mb-4 font-semibold uppercase tracking-widest text-orange-400">JRC Finds</p>
          <h1 className="max-w-4xl text-4xl font-bold leading-tight md:text-6xl">
            Find useful products. Discover what is worth a closer look.
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-stone-300">
            We look across everyday product markets to surface interesting finds, practical ideas, and products worth researching — without limiting discovery to one hobby or category.
          </p>
          <a href="#how-we-choose" className="mt-8 inline-block rounded-lg bg-orange-600 px-7 py-3 font-semibold text-white transition hover:bg-orange-700">
            How we choose
          </a>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-6 py-20">
        <div className="mb-10">
          <p className="font-semibold uppercase tracking-widest text-orange-600">Explore broadly</p>
          <h2 className="mt-2 text-3xl font-bold">A wide range of everyday markets</h2>
          <p className="mt-3 max-w-3xl text-stone-600">
            Product interests change, new ideas emerge, and useful finds can come from almost anywhere. These are areas we may explore — not limits on what we cover.
          </p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {MARKET_AREAS.map((area) => (
            <article key={area.title} className="rounded-xl border border-stone-200 bg-white p-6">
              <span className="text-3xl" aria-hidden="true">{area.icon}</span>
              <h3 className="mt-4 font-bold text-stone-900">{area.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">{area.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="bg-stone-100 px-6 py-20">
        <div className="mx-auto max-w-7xl">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="font-semibold uppercase tracking-widest text-orange-600">Explore our boards</p>
              <h2 className="mt-2 text-3xl font-bold">Find your next useful idea</h2>
              <p className="mt-3 max-w-2xl text-stone-600">Focused product markets, with new boards added as worthwhile opportunities emerge.</p>
            </div>
            <Link to="/boards" className="font-semibold text-orange-600 hover:underline">View all boards →</Link>
          </div>
          {boards.length > 0 ? (
            <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {boards.map((board) => (
                <Link key={board.slug} to={"/boards/" + board.slug} className="rounded-xl border border-stone-200 bg-white p-5 transition hover:-translate-y-1 hover:shadow-md">
                  <h3 className="font-bold text-stone-900">{board.board_name}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-stone-600">{board.description}</p>
                  <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-orange-600">Explore →</p>
                </Link>
              ))}
            </div>
          ) : (
            <p className="mt-8 text-sm text-stone-500">New market boards will appear here as they are established.</p>
          )}
        </div>
      </section>

      <section id="how-we-choose" className="bg-white px-6 py-20">
        <div className="mx-auto max-w-6xl">
          <p className="font-semibold uppercase tracking-widest text-orange-600">Our approach</p>
          <h2 className="mt-2 text-3xl font-bold">Curiosity first. Evidence before recommendations.</h2>
          <div className="mt-10 grid gap-8 md:grid-cols-3">
            <article>
              <h3 className="font-bold">Watch the market</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">We pay attention to emerging interest as well as established categories, looking for changes over time rather than relying on a single spike.</p>
            </article>
            <article>
              <h3 className="font-bold">Research the details</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">A trend is a reason to investigate, not proof that a product sells or is right for everyone. Product facts and availability must be checked separately.</p>
            </article>
            <article>
              <h3 className="font-bold">Keep it useful</h3>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">Our goal is to make it easier to discover relevant ideas and compare practical options without hype or unsupported claims.</p>
            </article>
          </div>
        </div>
      </section>
    </>
  );
}

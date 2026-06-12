import { useState } from "react";
import { BookOpen, Clock, Tag, ChevronRight, X, User, Calendar } from "lucide-react";

interface Article {
  id: string;
  title: string;
  subtitle: string;
  category: "Threat Intelligence" | "ML Methods" | "Case Studies" | "Industry Reports";
  author: string;
  date: string;
  readTime: number;
  tags: string[];
  featured?: boolean;
  status: "published" | "ongoing";
  body: Section[];
}

interface Section {
  heading?: string;
  content: string;
}

const CATEGORY_COLORS: Record<string, string> = {
  "Threat Intelligence": "#E8192C",
  "ML Methods": "#1565C0",
  "Case Studies": "#FFB300",
  "Industry Reports": "#00CC6A",
};

const ARTICLES: Article[] = [];

export function Research() {
  const [selectedArticle, setSelectedArticle] = useState<Article | null>(null);
  const [activeCategory, setActiveCategory] = useState<string>("All");

  const categories = ["All", "Threat Intelligence", "ML Methods", "Case Studies", "Industry Reports"];

  const filtered = activeCategory === "All"
    ? ARTICLES
    : ARTICLES.filter(a => a.category === activeCategory);

  const featured = ARTICLES.find(a => a.featured);

  if (selectedArticle) {
    return <ArticleView article={selectedArticle} onBack={() => setSelectedArticle(null)} />;
  }

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div>
        <h1 className="font-display text-2xl text-text-primary tracking-wide">SECURITY RESEARCH</h1>
        <p className="text-text-muted text-sm mt-1">
          Ongoing research, threat intelligence, and case studies from the FraudSense team.
        </p>
      </div>

      {/* Featured */}
      {featured && activeCategory === "All" && (
        <div
          className="border-l-4 border-fraud p-6 cursor-pointer hover:bg-elevated transition-colors border border-border"
          onClick={() => setSelectedArticle(featured)}
        >
          <div className="flex items-center gap-2 mb-3">
            <span className="text-[10px] font-bold uppercase tracking-widest text-fraud">Featured Research</span>
            {featured.status === "ongoing" && (
              <span className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-widest text-warning">
                <span className="w-1.5 h-1.5 rounded-full bg-warning animate-pulse inline-block" />
                Ongoing
              </span>
            )}
          </div>
          <h2 className="font-display text-xl text-text-primary leading-tight mb-2">{featured.title}</h2>
          <p className="text-text-secondary text-sm leading-relaxed mb-4">{featured.subtitle}</p>
          <div className="flex items-center gap-4 text-text-muted text-xs">
            <span className="flex items-center gap-1"><User size={11} /> {featured.author}</span>
            <span className="flex items-center gap-1"><Calendar size={11} /> {featured.date}</span>
            <span className="flex items-center gap-1"><Clock size={11} /> {featured.readTime} min read</span>
          </div>
          <div className="flex items-center gap-1.5 mt-3 flex-wrap">
            {featured.tags.map(t => (
              <span key={t} className="text-[10px] px-2 py-0.5 bg-elevated text-text-muted font-medium">{t}</span>
            ))}
          </div>
        </div>
      )}

      {/* Category filter */}
      <div className="flex gap-2 flex-wrap">
        {categories.map(cat => (
          <button
            key={cat}
            onClick={() => setActiveCategory(cat)}
            className={`px-3 py-1.5 text-xs font-semibold uppercase tracking-wider transition-colors ${
              activeCategory === cat
                ? "bg-fraud text-text-primary"
                : "bg-elevated text-text-muted hover:text-text-primary"
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Article grid */}
      {filtered.filter(a => activeCategory !== "All" || !a.featured).length === 0 ? (
        <div className="py-16 text-center">
          <BookOpen size={32} className="text-text-muted mx-auto mb-4" />
          <p className="text-text-muted text-sm">No articles published yet.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filtered.filter(a => activeCategory !== "All" || !a.featured).map(article => (
            <ArticleCard key={article.id} article={article} onClick={() => setSelectedArticle(article)} />
          ))}
        </div>
      )}
    </div>
  );
}

function ArticleCard({ article, onClick }: { article: Article; onClick: () => void }) {
  const color = CATEGORY_COLORS[article.category];
  return (
    <div
      className="p-5 cursor-pointer hover:bg-elevated transition-colors group border border-border"
      onClick={onClick}
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-[10px] font-bold uppercase tracking-widest" style={{ color }}>
          {article.category}
        </span>
        <div className="flex items-center gap-2">
          {article.status === "ongoing" && (
            <span className="flex items-center gap-1 text-[10px] font-bold uppercase text-warning">
              <span className="w-1.5 h-1.5 rounded-full bg-warning animate-pulse inline-block" />
              Ongoing
            </span>
          )}
          <ChevronRight size={14} className="text-text-muted group-hover:text-text-primary transition-colors" />
        </div>
      </div>
      <h3 className="font-semibold text-text-primary text-sm leading-snug mb-2">{article.title}</h3>
      <p className="text-text-muted text-xs leading-relaxed mb-4 line-clamp-2">{article.subtitle}</p>
      <div className="flex items-center gap-3 text-text-muted text-xs">
        <span className="flex items-center gap-1"><Calendar size={10} /> {article.date}</span>
        <span className="flex items-center gap-1"><Clock size={10} /> {article.readTime} min</span>
      </div>
      <div className="flex gap-1.5 mt-3 flex-wrap">
        {article.tags.slice(0, 3).map(t => (
          <span key={t} className="text-[10px] px-1.5 py-0.5 bg-elevated text-text-muted">{t}</span>
        ))}
      </div>
    </div>
  );
}

function ArticleView({ article, onBack }: { article: Article; onBack: () => void }) {
  const color = CATEGORY_COLORS[article.category];
  return (
    <div className="p-6 max-w-3xl">
      <button
        onClick={onBack}
        className="flex items-center gap-2 text-text-muted hover:text-text-primary text-sm font-medium mb-6 transition-colors"
      >
        <X size={14} /> Close
      </button>

      <div className="mb-2 flex items-center gap-3">
        <span className="text-[10px] font-bold uppercase tracking-widest" style={{ color }}>
          {article.category}
        </span>
        {article.status === "ongoing" && (
          <span className="flex items-center gap-1 text-[10px] font-bold uppercase text-warning">
            <span className="w-1.5 h-1.5 rounded-full bg-warning animate-pulse inline-block" />
            Ongoing Research
          </span>
        )}
      </div>

      <h1 className="font-display text-2xl text-text-primary leading-tight mb-3">{article.title}</h1>
      <p className="text-text-secondary text-base leading-relaxed mb-5">{article.subtitle}</p>

      <div className="flex items-center gap-4 text-text-muted text-xs mb-5 pb-5 border-b border-elevated">
        <span className="flex items-center gap-1.5"><User size={12} /> {article.author}</span>
        <span className="flex items-center gap-1.5"><Calendar size={12} /> {article.date}</span>
        <span className="flex items-center gap-1.5"><Clock size={12} /> {article.readTime} min read</span>
      </div>

      <div className="flex gap-1.5 mb-8 flex-wrap">
        {article.tags.map(t => (
          <span key={t} className="flex items-center gap-1 text-[10px] px-2 py-1 bg-elevated text-text-muted font-medium">
            <Tag size={9} /> {t}
          </span>
        ))}
      </div>

      <div className="space-y-7">
        {article.body.map((section, i) => (
          <div key={i}>
            {section.heading && (
              <h2 className="font-display text-base text-text-primary mb-2 tracking-wide">{section.heading}</h2>
            )}
            <p className="text-text-secondary text-sm leading-7">{section.content}</p>
          </div>
        ))}
      </div>

      <div className="mt-10 pt-6 border-t border-elevated">
        <p className="text-text-muted text-xs">
          © {new Date().getFullYear()} FraudSense ZM Research Team. All findings are based on platform data and publicly available sources.
        </p>
      </div>
    </div>
  );
}

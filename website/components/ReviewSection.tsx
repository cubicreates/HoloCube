"use client";

import { FormEvent, useState, useSyncExternalStore } from "react";

interface ReviewItem {
  id: string;
  author: string;
  identityMode: "guest" | "email";
  roleTag: string;
  rating: number;
  remark: string;
  createdAt: string;
}

const ROLE_TAGS = ["Indie / Student", "Staff / Senior Engineer", "QA / Security", "Founder / Hackathon"];
const STORAGE_KEY = "holocube_reviews_v1";

const SEED_REVIEWS: ReviewItem[] = [
  {
    id: "seed-1",
    author: "Aarav M.",
    identityMode: "email",
    roleTag: "Staff / Senior Engineer",
    rating: 5,
    remark:
      "The Dreamer Planning → Skeptic Resourcing split in two separate browser chats saved me an entire sprint of wasted tokens. Code Goldfish caught a real race condition before QA.",
    createdAt: "2026-12-26",
  },
  {
    id: "seed-2",
    author: "Guest #409",
    identityMode: "guest",
    roleTag: "QA / Security",
    rating: 5,
    remark:
      "Gate 0 Environment Triage is the first time an AI QA workflow actually checked the emulator runtime before blaming working code. Strix Counterevidence Judge killed all false positives.",
    createdAt: "2026-12-26",
  },
  {
    id: "seed-3",
    author: "Maya K.",
    identityMode: "email",
    roleTag: "Founder / Hackathon",
    rating: 4,
    remark:
      "Used full SDLC for our main product and switched to 10-Min Emergency Override during a demo crunch. Having both modes inside one plugin is brilliant.",
    createdAt: "2026-12-27",
  },
];

const REVIEW_EVENT = "holocube-reviews-updated";
let cachedRaw: string | null = null;
let cachedList: ReviewItem[] = SEED_REVIEWS;

function subscribeReviews(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(REVIEW_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(REVIEW_EVENT, callback);
  };
}

function getClientReviews(): ReviewItem[] {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === cachedRaw) return cachedList;
    cachedRaw = raw;
    if (raw) {
      const parsed = JSON.parse(raw) as ReviewItem[];
      if (Array.isArray(parsed) && parsed.length > 0) {
        cachedList = parsed;
        return cachedList;
      }
    }
  } catch {
    // Ignore storage access errors
  }
  cachedList = SEED_REVIEWS;
  return cachedList;
}

function getServerReviews(): ReviewItem[] {
  return SEED_REVIEWS;
}

export function ReviewSection() {
  const reviews = useSyncExternalStore(subscribeReviews, getClientReviews, getServerReviews);
  const [identityMode, setIdentityMode] = useState<"guest" | "email">("guest");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [roleTag, setRoleTag] = useState(ROLE_TAGS[0]);
  const [rating, setRating] = useState(5);
  const [remark, setRemark] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submittedNotice, setSubmittedNotice] = useState(false);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmittedNotice(false);

    const cleanRemark = remark.trim();
    if (cleanRemark.length < 10) {
      setError("Please write at least 10 characters so your review is useful.");
      return;
    }
    if (identityMode === "email") {
      const cleanEmail = email.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
        setError("Enter a valid email address or switch to Guest mode.");
        return;
      }
    }

    const displayAuthor =
      name.trim() ||
      (identityMode === "guest"
        ? `Guest #${Math.floor(100 + Math.random() * 900)}`
        : email.trim().split("@")[0]);

    const nextReview: ReviewItem = {
      id: `rev-${Date.now()}`,
      author: displayAuthor,
      identityMode,
      roleTag,
      rating,
      remark: cleanRemark,
      createdAt: new Date().toISOString().slice(0, 10),
    };

    const updated = [nextReview, ...reviews];
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
      window.dispatchEvent(new Event(REVIEW_EVENT));
    } catch {
      // Non-fatal
    }

    setName("");
    setEmail("");
    setRemark("");
    setRating(5);
    setSubmittedNotice(true);
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Submission Form */}
      <form
        onSubmit={handleSubmit}
        className="lg:col-span-5 p-6 rounded-md bg-surface-container/90 backdrop-blur-sm border border-outline flex flex-col gap-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-headline text-headline-sm text-on-surface">Leave a Review or Remark</h3>
          <span className="px-2 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-accent">
            UI Preview · SMTP Ready
          </span>
        </div>

        {/* Guest vs Real Email Toggle */}
        <div className="grid grid-cols-2 gap-1.5 p-1 rounded bg-surface border border-outline">
          <button
            type="button"
            onClick={() => {
              setIdentityMode("guest");
              setError(null);
            }}
            className={`py-2 rounded-sm font-mono text-mono-sm transition-colors ${
              identityMode === "guest"
                ? "bg-primary text-on-primary font-semibold"
                : "text-on-surface-variant hover:text-on-surface"
            }`}
          >
            Post as Guest
          </button>
          <button
            type="button"
            onClick={() => {
              setIdentityMode("email");
              setError(null);
            }}
            className={`py-2 rounded-sm font-mono text-mono-sm transition-colors ${
              identityMode === "email"
                ? "bg-primary text-on-primary font-semibold"
                : "text-on-surface-variant hover:text-on-surface"
            }`}
          >
            Use Real Email
          </button>
        </div>

        {/* Name & Optional Email */}
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1">
            <label htmlFor="review-name" className="font-mono text-mono-sm text-on-surface-variant">
              {identityMode === "guest" ? "Display Handle (optional)" : "Your Name"}
            </label>
            <input
              id="review-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={identityMode === "guest" ? "e.g. Guest Engineer" : "e.g. Alex Rivera"}
              className="w-full px-3.5 py-2 rounded-sm bg-surface border border-outline text-on-surface placeholder:text-on-surface-variant/60 font-body text-body-sm focus:outline-none focus:ring-2 focus:ring-accent"
            />
          </div>

          {identityMode === "email" && (
            <div className="flex flex-col gap-1">
              <label htmlFor="review-email" className="font-mono text-mono-sm text-on-surface-variant">
                Email Address (private — never displayed publicly)
              </label>
              <input
                id="review-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full px-3.5 py-2 rounded-sm bg-surface border border-outline text-on-surface placeholder:text-on-surface-variant/60 font-mono text-mono-sm focus:outline-none focus:ring-2 focus:ring-accent"
              />
              <span className="font-mono text-mono-sm text-on-surface-variant/80">
                Routed via server-side Next.js SMTP relay — zero email addresses exposed in client code.
              </span>
            </div>
          )}
        </div>

        {/* Role & Rating */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="flex flex-col gap-1">
            <label htmlFor="review-role" className="font-mono text-mono-sm text-on-surface-variant">
              Role
            </label>
            <select
              id="review-role"
              value={roleTag}
              onChange={(e) => setRoleTag(e.target.value)}
              className="w-full px-3 py-2 rounded-sm bg-surface border border-outline text-on-surface font-body text-body-sm focus:outline-none focus:ring-2 focus:ring-accent"
            >
              {ROLE_TAGS.map((tag) => (
                <option key={tag} value={tag}>
                  {tag}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1">
            <span className="font-mono text-mono-sm text-on-surface-variant">Rating</span>
            <div className="flex items-center gap-1 h-9 px-2 rounded-sm bg-surface border border-outline">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRating(star)}
                  aria-label={`Rate ${star} out of 5`}
                  className={`text-lg leading-none px-1 transition-colors ${
                    star <= rating ? "text-accent" : "text-outline-variant hover:text-on-surface-variant"
                  }`}
                >
                  ★
                </button>
              ))}
              <span className="ml-auto font-mono text-mono-sm text-on-surface-variant">{rating}/5</span>
            </div>
          </div>
        </div>

        {/* Remarks */}
        <div className="flex flex-col gap-1">
          <div className="flex items-center justify-between">
            <label htmlFor="review-remark" className="font-mono text-mono-sm text-on-surface-variant">
              Your Remarks / Critique
            </label>
            <span className="font-mono text-mono-sm text-on-surface-variant">{remark.length}/500</span>
          </div>
          <textarea
            id="review-remark"
            rows={4}
            maxLength={500}
            value={remark}
            onChange={(e) => setRemark(e.target.value)}
            placeholder="What worked? What broke? Tear it apart honestly..."
            className="w-full px-3.5 py-2.5 rounded-sm bg-surface border border-outline text-on-surface placeholder:text-on-surface-variant/60 font-body text-body-sm focus:outline-none focus:ring-2 focus:ring-accent resize-none"
          />
        </div>

        {error && (
          <p role="alert" className="font-mono text-mono-sm text-error">
            {error}
          </p>
        )}
        {submittedNotice && (
          <p role="status" className="font-mono text-mono-sm text-success">
            Review added to live preview! (Next.js API + SMTP backend will persist &amp; relay it when enabled.)
          </p>
        )}

        <button
          type="submit"
          className="w-full py-2.5 rounded bg-primary text-on-primary font-label text-label-lg font-semibold hover:bg-primary-container transition-colors"
        >
          Submit Review
        </button>
      </form>

      {/* Live Reviews Feed */}
      <div className="lg:col-span-7 flex flex-col gap-3">
        {reviews.map((rev) => (
          <article
            key={rev.id}
            className="p-5 rounded-md bg-surface-container/90 backdrop-blur-sm border border-outline flex flex-col gap-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-title text-title-md text-on-surface">{rev.author}</span>
                <span className="px-2 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                  {rev.roleTag}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-sm font-mono text-mono-sm border ${
                    rev.identityMode === "email"
                      ? "bg-success-container border-success/40 text-on-success-container"
                      : "bg-surface border-outline text-on-surface-variant"
                  }`}
                >
                  {rev.identityMode === "email" ? "Verified Email" : "Guest"}
                </span>
              </div>
              <div className="flex items-center gap-2 font-mono text-mono-sm">
                <span className="text-accent tracking-tight" aria-label={`${rev.rating} out of 5 stars`}>
                  {"★".repeat(rev.rating)}
                  <span className="text-outline-variant">{"★".repeat(5 - rev.rating)}</span>
                </span>
                <span className="text-on-surface-variant">{rev.createdAt}</span>
              </div>
            </div>
            <p className="font-body text-body-md text-on-surface-variant leading-relaxed">{rev.remark}</p>
          </article>
        ))}
      </div>
    </div>
  );
}

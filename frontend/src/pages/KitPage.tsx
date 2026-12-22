import { type ReactNode } from "react";
import {
  Button,
  Panel,
  Field,
  TextAreaField,
  PaperSheet,
  MarkProof,
  MarkFlag,
  MarginNote,
  CitationChip,
  TopNav,
  Sidebar,
  ScoreRing,
  ScanLine,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  UploadTray,
  BeforeAfterWorkspace,
} from "@/ui";

/**
 * Hidden component catalogue — route: /__kit
 * Every DESIGN.md component in both themes. Dev-only reference;
 * not linked from navigation.
 */

/* Literal class names only — Tailwind's scanner cannot see template strings. */
const SWATCHES: Array<[label: string, className: string]> = [
  ["canvas", "bg-canvas"],
  ["surface", "bg-surface"],
  ["raised", "bg-raised"],
  ["hairline", "bg-hairline"],
  ["ink", "bg-ink"],
  ["muted", "bg-muted"],
  ["paper", "bg-paper"],
  ["proof", "bg-proof"],
  ["flag", "bg-flag"],
  ["ok", "bg-ok"],
];

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-md">
      <h2 className="border-b border-hairline pb-xs font-mono text-mono uppercase tracking-[0.18em] text-muted">
        {title}
      </h2>
      {children}
    </section>
  );
}

function ThemePane({ scope, label }: { scope: "dark" | "light"; label: string }) {
  return (
    <div className={scope}>
      <div className="rounded-lg border border-hairline bg-canvas p-xl text-ink">
        <p className="mb-lg font-mono text-mono uppercase tracking-[0.2em] text-muted">
          theme · {label}
        </p>

        <div className="flex flex-col gap-section">
          <Section title="Type scale">
            <p className="font-display text-display-xl">Display xl</p>
            <p className="font-display text-display-lg">Display lg</p>
            <p className="font-display text-display-md">Display md</p>
            <p className="text-title">Title — interface heading</p>
            <p className="text-body">
              Body — the reading size, 68 characters maximum in prose.
            </p>
            <p className="text-body-sm text-muted">Body small — secondary copy.</p>
            <p className="text-label text-muted">LABEL · 13px medium</p>
            <p className="font-mono text-mono">mono — [12] citations, 3.4% · 00:42</p>
            <p className="font-display text-sheet">
              Sheet — the serif voice inside paper (19px, 1.7 line height).
            </p>
          </Section>

          <Section title="Colour roles">
            <div className="grid grid-cols-2 gap-md sm:grid-cols-5">
              {SWATCHES.map(([name, className]) => (
                <div key={name} className="flex flex-col gap-xs">
                  <div
                    className={`h-12 rounded-md border border-hairline ${className}`}
                    aria-hidden="true"
                  />
                  <span className="font-mono text-mono text-muted">{name}</span>
                </div>
              ))}
            </div>
          </Section>

          <Section title="Buttons">
            <div className="flex flex-wrap items-center gap-md">
              <Button>Primary action</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="on-light">On paper</Button>
              <Button disabled>Disabled</Button>
            </div>
          </Section>

          <Section title="Marks">
            <div className="flex flex-wrap items-center gap-md">
              <MarkProof>Checked</MarkProof>
              <MarkFlag>Flagged</MarkFlag>
              <CitationChip>[12] Smith, 2024 · 3.4%</CitationChip>
            </div>
          </Section>

          <Section title="Fields">
            <div className="grid max-w-xl gap-md">
              <Field label="Email address" placeholder="you@university.edu" />
              <TextAreaField
                label="Draft text"
                placeholder="Paste a paragraph to check…"
                rows={3}
                hint="Demo field — nothing is submitted here."
              />
            </div>
          </Section>

          <Section title="Surfaces">
            <div className="grid gap-lg lg:grid-cols-2">
              <PaperSheet label="Demo sheet">
                <p>
                  Everything you read or write sits on warm paper. This is the
                  sheet voice: serif, 19px, ink on paper in both themes.
                </p>
              </PaperSheet>
              <div className="flex flex-col gap-md">
                <Panel>Panel — the quiet ink container.</Panel>
                <MarginNote>Margin note — an annotation beside the sheet.</MarginNote>
              </div>
            </div>
          </Section>

          <Section title="Page header">
            <PageHeader
              eyebrow="integrity"
              title="Plagiarism check"
              subtitle="Scan content against billions of sources."
              actions={<Button>Run scan</Button>}
            />
          </Section>

          <Section title="Scores & scanning">
            <div className="flex flex-wrap items-center gap-xl">
              <ScoreRing score={92} tone="proof" label="original" />
              <ScoreRing score={64} tone="flag" label="similarity" />
              <div className="relative h-24 w-64 overflow-hidden rounded-md border border-hairline bg-surface">
                <ScanLine />
              </div>
            </div>
          </Section>

          <Section title="Upload tray">
            <div className="max-w-xl">
              <UploadTray
                fileName="demo-draft.pdf"
                fileSize={2_418_000}
                stage="uploading"
                uploadProgress={64}
              />
            </div>
          </Section>

          <Section title="States">
            <div className="grid gap-lg lg:grid-cols-3">
              <EmptyState
                title="No scans yet"
                description="Run your first check to see results here."
              />
              <ErrorState
                title="Scan failed"
                description="The server could not be reached."
                action={{ label: "Retry", onClick: () => undefined }}
              />
              <LoadingState title="Analyzing document" description="Comparing sources…" />
            </div>
          </Section>

          <Section title="Before / after workspace (Demo)">
            <BeforeAfterWorkspace
              before="Original draft text goes here."
              after="Humanized result text goes here."
              afterLabel="Result · Demo"
              reveal
              meta="Demo meta row — production shows real API data only."
            />
          </Section>

          <Section title="Top nav">
            <div className="overflow-hidden rounded-md border border-hairline">
              <TopNav
                left={<span className="font-display text-title">Academia<span className="rounded-sm bg-[var(--proof-fill)] px-xxs italic text-[var(--proof-text)]">AI</span></span>}
                actions={<Button variant="secondary">Account</Button>}
              >
                <span className="hidden text-label text-muted sm:inline">Workspace</span>
              </TopNav>
            </div>
          </Section>

          <Section title="Sidebar">
            <div className="overflow-hidden rounded-md border border-hairline">
              <div className="h-64">
                <Sidebar
                  className="h-64"
                  brand={<span className="font-display text-title">Academia<span className="rounded-sm bg-[var(--proof-fill)] px-xxs italic text-[var(--proof-text)]">AI</span></span>}
                  footer={<span className="text-label text-muted">Demo account</span>}
                >
                  <p className="text-label text-muted">Navigation arrives with the shell in Phase 3.</p>
                </Sidebar>
              </div>
            </div>
          </Section>
        </div>
      </div>
    </div>
  );
}

export default function KitPage() {
  return (
    <div className="min-h-screen bg-canvas">
      <div className="mx-auto flex max-w-container flex-col gap-xl px-lg py-xl">
        <header>
          <p className="font-mono text-mono uppercase tracking-[0.2em] text-muted">
            hidden route · /__kit
          </p>
          <h1 className="mt-xs font-display text-display-md text-ink">
            AcademiaAI UI kit
          </h1>
        </header>

        <ThemePane scope="dark" label="dark" />
        <ThemePane scope="light" label="light" />
      </div>
    </div>
  );
}

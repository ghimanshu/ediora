import { journalFeedProxy, feedOptions } from "@/lib/journal-feed-proxy";
export const runtime = "nodejs";
export const GET = journalFeedProxy("publication-tree");
export const OPTIONS = feedOptions;

"use client";
import type { ComponentProps } from "react";
import PublicationEntityManager from "@/components/PublicationEntityManager";
export default function VolumeManager(props: Omit<ComponentProps<typeof PublicationEntityManager>, "kind" | "search"> & { search?: string }) {
  return <PublicationEntityManager {...props} kind="volumes" search={props.search || ""} />;
}

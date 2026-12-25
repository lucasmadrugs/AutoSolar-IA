"use client";

import { ProjectRecovery } from "@/components/project/ProjectRecovery";

export default function ProjectError({ error, retry }: { error: unknown; retry: () => void }) {
  return <ProjectRecovery error={error} retry={retry} />;
}

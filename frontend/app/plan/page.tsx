import { PlanView } from "@/components/plan/PlanView";

export default async function PlanPage({
  searchParams,
}: {
  searchParams: Promise<{ profile_id?: string; plan_id?: string; share?: string }>;
}) {
  const params = await searchParams;
  return (
    <PlanView
      initialProfileId={params.profile_id}
      initialPlanId={params.plan_id}
      initialShareToken={params.share}
    />
  );
}

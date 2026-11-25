import { PlanView } from "@/components/plan/PlanView";

export default async function PlanPage({
  searchParams,
}: {
  searchParams: Promise<{ profile_id?: string }>;
}) {
  const params = await searchParams;
  return <PlanView initialProfileId={params.profile_id} />;
}

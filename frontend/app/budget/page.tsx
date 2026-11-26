import { BudgetView } from "@/components/budget/BudgetView";

export default async function BudgetPage({
  searchParams,
}: {
  searchParams: Promise<{ plan_id?: string }>;
}) {
  const params = await searchParams;
  return <BudgetView initialPlanId={params.plan_id} />;
}

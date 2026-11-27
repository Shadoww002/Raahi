import { BudgetView } from "@/components/budget/BudgetView";
import type { BudgetCategory } from "@/lib/types";

const VALID_CATEGORIES = new Set<BudgetCategory>([
  "stay",
  "food",
  "transport",
  "entry",
  "buffer",
]);

export default async function BudgetPage({
  searchParams,
}: {
  searchParams: Promise<{
    plan_id?: string;
    day?: string;
    category?: string;
    title?: string;
    amount?: string;
  }>;
}) {
  const params = await searchParams;
  const parsedDay = params.day ? Number.parseInt(params.day, 10) : undefined;
  const parsedAmount = params.amount ? Number.parseInt(params.amount, 10) : undefined;
  const parsedCat = VALID_CATEGORIES.has(params.category as BudgetCategory)
    ? (params.category as BudgetCategory)
    : undefined;

  const hasDraft = Boolean(params.title || parsedAmount !== undefined || parsedCat || parsedDay);

  return (
    <BudgetView
      initialPlanId={params.plan_id}
      initialExpenseDraft={
        hasDraft
          ? {
              dayNumber: parsedDay && parsedDay > 0 ? parsedDay : undefined,
              category: parsedCat,
              title: params.title,
              amountInr:
                parsedAmount !== undefined && !Number.isNaN(parsedAmount) && parsedAmount >= 0
                  ? parsedAmount
                  : undefined,
            }
          : undefined
      }
    />
  );
}

import { RouteMapView } from "@/components/map/RouteMapView";

export default async function MapPage({
  searchParams,
}: {
  searchParams: Promise<{ plan_id?: string }>;
}) {
  const params = await searchParams;
  return <RouteMapView initialPlanId={params.plan_id} />;
}

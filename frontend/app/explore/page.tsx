import { ExploreView } from "@/components/explore/ExploreView";

export default async function ExplorePage({
  searchParams,
}: {
  searchParams: Promise<{ profile_id?: string }>;
}) {
  const params = await searchParams;
  return <ExploreView initialProfileId={params.profile_id} />;
}

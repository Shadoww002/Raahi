import { TransportView } from "@/components/transport/TransportView";

export default async function TransportPage({
  searchParams,
}: {
  searchParams: Promise<{ profile_id?: string }>;
}) {
  const params = await searchParams;
  return <TransportView initialProfileId={params.profile_id} />;
}

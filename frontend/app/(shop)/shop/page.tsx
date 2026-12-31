import { Catalogue, type Query } from "@/components/catalogue";

export const metadata = { title: "Shop all", alternates: { canonical: "/shop" } };

export default async function Shop({ searchParams }: { searchParams: Promise<Query> }) {
  return <Catalogue heading="All pieces" query={await searchParams} path="/shop" />;
}

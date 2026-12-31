import { notFound } from "next/navigation";
import { Catalogue, type Query } from "@/components/catalogue";
import { get } from "@/lib/server";
import type { Category } from "@/lib/types";

type Props = { params: Promise<{ slug: string }>; searchParams: Promise<Query> };

const find = async (slug: string) => (await get<Category[]>("categories")).find((c) => c.slug === slug) ?? notFound();

export async function generateMetadata({ params }: Props) {
  const c = await find((await params).slug);
  return { title: c.name, description: c.description, alternates: { canonical: `/category/${c.slug}` }, openGraph: { images: c.image ? [c.image] : [] } };
}

export default async function Listing({ params, searchParams }: Props) {
  const c = await find((await params).slug);
  return <Catalogue heading={c.name} intro={c.description} query={await searchParams} fixed={{ category: c.slug }} path={`/category/${c.slug}`} />;
}

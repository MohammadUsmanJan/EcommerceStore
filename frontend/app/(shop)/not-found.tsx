import Link from "next/link";

export default function NotFound() {
  return <div className="wrap py-24 text-center"><h1>Page not found</h1><p className="my-4">That page or piece is no longer here.</p><Link href="/shop" className="btn">Browse the collection</Link></div>;
}

import { Compass } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { EmptyState } from "@/components/layout/States";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  const { t } = useTranslation();
  return (
    <EmptyState
      className="mt-10"
      icon={<Compass className="size-5" aria-hidden />}
      title={t("common.notFound")}
      body={t("common.notFoundBody")}
      action={
        <Button asChild variant="outline">
          <Link to="/">{t("common.goHome")}</Link>
        </Button>
      }
    />
  );
}

import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter } from "react-router";
import { AppShell } from "@/components/layout/AppShell";
import { PageSkeleton } from "@/components/layout/States";
import { HomePage } from "@/features/home/HomePage";

// a visão geral vem no pacote principal; as outras páginas carregam sob demanda
const CreatePage = lazy(() => import("@/features/create/CreatePage"));
const LibraryPage = lazy(() => import("@/features/library/LibraryPage"));
const VideoPage = lazy(() => import("@/features/video/VideoPage"));
const PublishingPage = lazy(() => import("@/features/publishing/PublishingPage"));
const PlansPage = lazy(() => import("@/features/plans/PlansPage"));
const AccountPage = lazy(() => import("@/features/settings/AccountPage"));
const NotFound = lazy(() => import("@/features/home/NotFound"));

const s = (el: ReactNode) => <Suspense fallback={<PageSkeleton />}>{el}</Suspense>;

export const routes = [
  {
    element: <AppShell />,
    children: [
      { path: "/", element: <HomePage /> },
      { path: "/criar", element: s(<CreatePage />) },
      { path: "/meus-videos", element: s(<LibraryPage />) },
      { path: "/anuncio/:id", element: s(<VideoPage />) },
      { path: "/publicacoes", element: s(<PublishingPage />) },
      { path: "/meu-plano", element: s(<PlansPage />) },
      { path: "/minha-conta", element: s(<AccountPage />) },
      { path: "*", element: s(<NotFound />) },
    ],
  },
];

export const router = createBrowserRouter(routes);

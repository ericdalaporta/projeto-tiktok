import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter, Navigate } from "react-router";
import { AppShell } from "@/components/layout/AppShell";
import { PageSkeleton } from "@/components/layout/States";
import { HomePage } from "@/features/home/HomePage";

// a visão geral vem no pacote principal; as outras páginas carregam sob demanda
const CreatePage = lazy(() => import("@/features/create/CreatePage"));
const LibraryPage = lazy(() => import("@/features/library/LibraryPage"));
const VideoPage = lazy(() => import("@/features/video/VideoPage"));
const PublishingPage = lazy(() => import("@/features/publishing/PublishingPage"));
const SettingsPage = lazy(() => import("@/features/settings/SettingsPage"));
const RadarPage = lazy(() => import("@/features/radar/RadarPage"));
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
      { path: "/configuracoes", element: s(<SettingsPage />) },
      { path: "/radar", element: s(<RadarPage />) },
      // endereços antigos: o plano e a conta agora moram em Configurações
      { path: "/meu-plano", element: <Navigate to="/configuracoes#plano" replace /> },
      { path: "/minha-conta", element: <Navigate to="/configuracoes" replace /> },
      { path: "*", element: s(<NotFound />) },
    ],
  },
];

export const router = createBrowserRouter(routes);

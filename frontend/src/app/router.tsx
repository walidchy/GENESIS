import { createBrowserRouter, type RouteObject } from 'react-router';

import { LandingPage } from '../features/landing/LandingPage';
import { SimulationPage } from '../features/world/SimulationPage';
import { NotFoundPage } from './NotFoundPage';
import { RootLayout } from './RootLayout';

export const routes: RouteObject[] = [
  {
    path: '/',
    element: <RootLayout />,
    children: [
      { index: true, element: <LandingPage /> },
      { path: 'world', element: <SimulationPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
];

export function createAppRouter() {
  return createBrowserRouter(routes);
}

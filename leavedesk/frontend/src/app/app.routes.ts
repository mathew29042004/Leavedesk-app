import { Routes } from '@angular/router';
import { loginGuard, managerGuard } from './core/auth/guards';
import { LoginPage } from './features/login/login-page';

export const routes: Routes = [
  { path: 'login', title: 'Sign in - LeaveDesk', component: LoginPage },
  {
    path: 'leave',
    title: 'My leave - LeaveDesk',
    loadComponent: () => import('./features/leave/my-leave-page').then((m) => m.MyLeavePage),
    canActivate: [loginGuard],
  },
  {
    path: 'leave/apply',
    title: 'Apply for leave - LeaveDesk',
    loadComponent: () => import('./features/leave/apply-page').then((m) => m.ApplyPage),
    canActivate: [loginGuard],
  },
  {
    path: 'approvals',
    title: 'Approvals - LeaveDesk',
    loadComponent: () => import('./features/approvals/approvals-page').then((m) => m.ApprovalsPage),
    canActivate: [loginGuard, managerGuard],
  },
  {
    path: 'calendar',
    title: 'Calendar - LeaveDesk',
    loadComponent: () => import('./features/calendar/calendar-page').then((m) => m.CalendarPage),
    canActivate: [loginGuard, managerGuard],
  },
  { path: '**', redirectTo: 'leave' },
];

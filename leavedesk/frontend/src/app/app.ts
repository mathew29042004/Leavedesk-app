import { Component, effect, inject, untracked } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthStore } from './core/auth/auth-store';
import { ThemeStore } from './core/theme';
import { NotificationBell } from './features/notifications/notification-bell';
import { NotificationsStore } from './features/notifications/notifications-store';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, NotificationBell],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  private router = inject(Router);
  private notifications = inject(NotificationsStore);
  auth = inject(AuthStore);
  theme = inject(ThemeStore);

  constructor() {
    // open the live stream after login, close it on logout
    effect(() => {
      const token = this.auth.token();
      untracked(() => {
        if (token) {
          this.notifications.connect(token);
        } else {
          this.notifications.disconnect();
        }
      });
    });
  }

  logout() {
    this.auth.logout();
    this.router.navigateByUrl('/login');
  }
}

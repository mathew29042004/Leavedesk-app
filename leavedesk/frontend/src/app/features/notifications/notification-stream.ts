import { Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import { AppNotification } from '../../core/models';

@Injectable({ providedIn: 'root' })
export class NotificationStream {
  // EventSource cannot send headers, so the token goes in the address
  open(token: string): Observable<AppNotification> {
    return new Observable((subscriber) => {
      const source = new EventSource(`/api/notifications/stream?access_token=${token}`);
      source.addEventListener('notification', (event) => {
        subscriber.next(JSON.parse(event.data));
      });
      return () => source.close();
    });
  }
}

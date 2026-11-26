import { TitleCasePipe } from '@angular/common';
import { Component, input } from '@angular/core';
import { LeaveStatus } from '../core/models';

@Component({
  selector: 'app-status-label',
  imports: [TitleCasePipe],
  template: `<span [class]="'label ' + status()">{{ status() | titlecase }}</span>`,
  styles: `
    .label {
      padding: 4px 12px;
      border-radius: 12px;
      font-size: 13px;
      font-weight: 500;
    }
    .PENDING {
      background: var(--pending);
      color: var(--pending-text);
    }
    .APPROVED {
      background: var(--approved);
      color: var(--approved-text);
    }
    .REJECTED {
      background: var(--rejected);
      color: var(--rejected-text);
    }
    .CANCELLED {
      background: var(--cancelled);
      color: var(--cancelled-text);
    }
  `,
})
export class StatusLabel {
  status = input.required<LeaveStatus>();
}

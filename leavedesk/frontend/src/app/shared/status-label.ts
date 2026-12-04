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
    /* a small dot that breathes: this one still waits for a decision */
    .PENDING::before {
      content: '';
      display: inline-block;
      width: 7px;
      height: 7px;
      margin-right: 6px;
      border-radius: 50%;
      background: currentColor;
      vertical-align: 1px;
    }
    @media (prefers-reduced-motion: no-preference) {
      .PENDING::before {
        animation: breathe 1.6s ease-in-out infinite;
      }
    }
    @keyframes breathe {
      50% {
        opacity: 0.25;
      }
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

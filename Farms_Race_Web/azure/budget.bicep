targetScope = 'subscription'

@description('Budget amount in the subscription billing currency, not the remaining credit balance.')
@minValue(1)
param monthlyAmount int

@description('First day of the current month in UTC, for example 2026-12-01T00:00:00Z.')
param startDate string

@description('Email address for budget alerts. This is prompted for when omitted at deployment.')
@secure()
param contactEmail string

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: 'farms-race-subscription-alert'
  properties: {
    amount: monthlyAmount
    category: 'Cost'
    timeGrain: 'Monthly'
    timePeriod: {
      startDate: startDate
    }
    notifications: {
      actual50: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 50
        thresholdType: 'Actual'
        contactEmails: [contactEmail]
      }
      actual80: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: [contactEmail]
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: [contactEmail]
      }
    }
  }
}

const { Encryptable } = require('@cofhe/sdk')
const { AbiCoder, keccak256 } = require('ethers')

// Run in each provider's own client. Only the SDK output enters submit().
async function prepareOffer(client, contractAddress, paise) {
  if (typeof paise !== 'bigint' || paise <= 0n || paise > (1n << 64n) - 1n)
    throw new Error('Expected a positive uint64 amount in paise')
  return client
    .encryptInputs([Encryptable.uint64(paise)])
    .setConsumingContract(contractAddress)
    .execute()
}

function bindTerms(roundId, provider, terms) {
  return keccak256(
    AbiCoder.defaultAbiCoder().encode(
      [
        'bytes32',
        'address',
        'tuple(uint32 netPence,uint32 receiptDay,uint32 validThroughDay)',
      ],
      [roundId, provider, terms],
    ),
  )
}

module.exports = { prepareOffer, bindTerms }
